"""Client project creation, listing, and Professional Project matching routes."""

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.api.routes.preferences import get_effective_preferences
from app.api.serializers import (
    fetch_professional_or_404,
    fetch_project_or_404,
    serialize_professional,
    serialize_project,
)
from app.core.security import (
    enforce_rate_limit,
    get_current_account,
    record_audit,
    require_roles,
)
from app.db.base import get_db
from app.db.models import (
    Account,
    ClientProfile,
    Engagement,
    Locality,
    Notification,
    Project,
    RecommendationLog,
    User,
)
from app.schemas.portal import (
    ProfessionalRecommendationsResponse,
    ProjectCreate,
    ProjectOut,
    ProjectRecommendationsResponse,
    RankedProfessionalMatchOut,
    RankedProjectMatchOut,
    StatusUpdate,
)
from app.services.matching import (
    default_professional_weights_dict,
    rank_professionals_for_project,
    rank_projects_for_professional,
)


router = APIRouter(tags=["projects"])
VALID_PROJECT_STATUSES = {"open", "active", "completed", "cancelled"}


@router.get("/projects", response_model=list[ProjectOut])
def list_projects(
    specialization: str | None = None,
    locality_id: int | None = None,
    status_filter: str | None = Query(default=None, alias="status"),
    client_id: int | None = None,
    search: str | None = None,
    limit: int = Query(default=30, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
) -> list[ProjectOut]:
    """List professional projects with filtering and pagination."""
    stmt = (
        select(Project)
        .options(
            selectinload(Project.client)
            .selectinload(ClientProfile.account)
            .selectinload(Account.user)
            .selectinload(User.locality),
            selectinload(Project.locality),
            selectinload(Project.engagements),
        )
        .order_by(Project.start_date.asc(), Project.id.desc())
    )
    projects = list(db.scalars(stmt).all())
    q = (search or "").strip().lower()

    results: list[ProjectOut] = []
    for p in projects:
        if specialization and p.specialization != specialization:
            continue
        if locality_id is not None and p.locality_id != locality_id:
            continue
        if status_filter and p.status != status_filter:
            continue
        if client_id is not None and p.client_id != client_id:
            continue
        if q and q not in p.title.lower() and q not in p.scope_summary.lower() and q not in p.locality.name.lower():
            continue
        results.append(serialize_project(p))
    return results[offset : offset + limit]


@router.post(
    "/projects", response_model=ProjectOut, status_code=status.HTTP_201_CREATED
)
def create_project(
    payload: ProjectCreate,
    request: Request,
    account: Account = Depends(require_roles("client")),
    db: Session = Depends(get_db),
) -> ProjectOut:
    """Create a professional project (enforces role='client' on server)."""
    enforce_rate_limit(request, "create_project")
    client = account.client_profile
    if client is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Client profile missing for account",
        )
    if payload.budget_max < payload.budget_min:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="budget_max must be >= budget_min",
        )
    if db.get(Locality, payload.locality_id) is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Locality {payload.locality_id} not found",
        )

    project = Project(
        client_id=client.id,
        title=payload.title.strip(),
        specialization=payload.specialization.strip(),
        scope_summary=payload.scope_summary.strip(),
        budget_min=payload.budget_min,
        budget_max=payload.budget_max,
        start_date=payload.start_date,
        duration_weeks=payload.duration_weeks,
        locality_id=payload.locality_id,
        required_qualifications=list(payload.required_qualifications),
        required_licenses=list(payload.required_licenses),
        preferred_specializations=list(payload.preferred_specializations),
        status="open",
    )
    db.add(project)
    client.total_projects_posted += 1
    db.flush()

    record_audit(
        db,
        account_id=account.id,
        action="project_created",
        resource_type="project",
        resource_id=project.id,
        detail=f"Created project '{project.title}'",
    )
    db.commit()
    created_project = fetch_project_or_404(db, project.id)

    eligible, _ = rank_professionals_for_project(db, created_project)
    for match in eligible[:3]:
        db.add(
            Notification(
                account_id=match.professional.account_id,
                type="project_recommendation",
                title=f"New {match.explanation.total_score:.0f}% Project Match: {created_project.title}",
                message=(
                    f"Budget INR {created_project.budget_min:,}–{created_project.budget_max:,} "
                    f"in {created_project.locality.name}."
                ),
                related_entity_type="project",
                related_entity_id=created_project.id,
            )
        )
    if eligible:
        db.commit()

    return serialize_project(created_project)


@router.get("/projects/{project_id}", response_model=ProjectOut)
def get_project(project_id: int, db: Session = Depends(get_db)) -> ProjectOut:
    return serialize_project(fetch_project_or_404(db, project_id))


@router.patch("/projects/{project_id}/status", response_model=ProjectOut)
def update_project_status(
    project_id: int,
    payload: StatusUpdate,
    account: Account = Depends(require_roles("client")),
    db: Session = Depends(get_db),
) -> ProjectOut:
    if payload.status not in VALID_PROJECT_STATUSES:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Invalid project status '{payload.status}'",
        )
    project = fetch_project_or_404(db, project_id)
    if account.client_profile is None or project.client_id != account.client_profile.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only the owning client can update this project's status",
        )
    project.status = payload.status
    record_audit(
        db,
        account_id=account.id,
        action="project_status_updated",
        resource_type="project",
        resource_id=project.id,
        detail=f"Status set to '{payload.status}'",
    )
    db.commit()
    return serialize_project(fetch_project_or_404(db, project.id))


@router.get(
    "/projects/{project_id}/recommendations",
    response_model=ProjectRecommendationsResponse,
)
def get_project_professional_recommendations(
    project_id: int,
    use_defaults: bool = False,
    account: Account = Depends(get_current_account),
    db: Session = Depends(get_db),
) -> ProjectRecommendationsResponse:
    """Return personalized ranked professionals for a client's project (owner-only)."""
    project = fetch_project_or_404(db, project_id)
    if account.role != "client" or account.client_profile is None or project.client_id != account.client_profile.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only the owning client can view candidate matches for this project",
        )

    if use_defaults:
        weights, hard_filters = default_professional_weights_dict(), {}
    else:
        weights, hard_filters = get_effective_preferences(
            db, account.id, "professional_project"
        )

    eligible, excluded = rank_professionals_for_project(
        db, project, custom_weights=weights, hard_filters=hard_filters
    )
    db.add(
        RecommendationLog(
            account_id=account.id,
            context="professional_project",
            target_type="project",
            target_id=project.id,
            ranked_candidate_ids=[item.professional.id for item in eligible[:10]],
            weights_used=weights,
        )
    )
    db.commit()

    eng_by_prof = {
        eng.professional_id: eng for eng in project.engagements if eng.professional_id
    }

    def _to_ranked_prof(item) -> RankedProfessionalMatchOut:
        eng = eng_by_prof.get(item.professional.id)
        return RankedProfessionalMatchOut(
            professional=serialize_professional(
                item.professional,
                include_phone=bool(eng and eng.contact_shared),
            ),
            match=item.explanation,
            existing_engagement_id=eng.id if eng else None,
            existing_engagement_status=eng.status if eng else None,
        )

    return ProjectRecommendationsResponse(
        project=serialize_project(project),
        weights_used=weights,
        eligible_matches=[_to_ranked_prof(item) for item in eligible],
        excluded_candidates=[_to_ranked_prof(item) for item in excluded],
    )


@router.get(
    "/professionals/{prof_id}/recommendations",
    response_model=ProfessionalRecommendationsResponse,
)
def get_professional_project_recommendations(
    prof_id: int,
    specialization: str | None = None,
    search: str | None = None,
    use_defaults: bool = False,
    account: Account = Depends(require_roles("professional")),
    db: Session = Depends(get_db),
) -> ProfessionalRecommendationsResponse:
    """Return personalized ranked projects for the owning professional."""
    prof = fetch_professional_or_404(db, prof_id)
    if prof.account_id != account.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You may only view personalized project recommendations for your own account",
        )

    if use_defaults:
        weights, hard_filters = default_professional_weights_dict(), {}
    else:
        weights, hard_filters = get_effective_preferences(
            db, account.id, "professional_project"
        )

    eligible, excluded = rank_projects_for_professional(
        db,
        prof,
        custom_weights=weights,
        hard_filters=hard_filters,
        specialization=specialization,
        search=search,
    )
    db.add(
        RecommendationLog(
            account_id=account.id,
            context="professional_project",
            target_type="professional",
            target_id=prof.id,
            ranked_candidate_ids=[item.project.id for item in eligible[:10]],
            weights_used=weights,
        )
    )
    db.commit()

    engagements = list(
        db.scalars(
            select(Engagement).where(
                Engagement.opportunity_type == "project",
                Engagement.professional_id == prof.id,
            )
        ).all()
    )
    eng_by_proj = {eng.project_id: eng for eng in engagements if eng.project_id}

    def _to_ranked_proj(item) -> RankedProjectMatchOut:
        eng = eng_by_proj.get(item.project.id)
        return RankedProjectMatchOut(
            project=serialize_project(item.project),
            match=item.explanation,
            existing_engagement_id=eng.id if eng else None,
            existing_engagement_status=eng.status if eng else None,
        )

    return ProfessionalRecommendationsResponse(
        professional=serialize_professional(prof, include_phone=True),
        weights_used=weights,
        eligible_matches=[_to_ranked_proj(item) for item in eligible],
        excluded_projects=[_to_ranked_proj(item) for item in excluded],
    )
