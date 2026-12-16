"""Daily-wage job listing, RBAC-protected posting, and personalized matching routes."""

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.api.routes.preferences import get_effective_preferences
from app.api.serializers import (
    fetch_job_or_404,
    fetch_worker_or_404,
    serialize_job,
    serialize_worker,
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
    EmployerProfile,
    Engagement,
    Job,
    JobSkill,
    Locality,
    Notification,
    RecommendationLog,
    Skill,
    User,
)
from app.schemas.portal import (
    JobCreate,
    JobOut,
    JobRecommendationsResponse,
    RankedJobMatchOut,
    RankedWorkerMatchOut,
    StatusUpdate,
    WorkerRecommendationsResponse,
)
from app.services.matching import rank_jobs_for_worker, rank_workers_for_job


router = APIRouter(tags=["jobs"])
VALID_JOB_STATUSES = {"open", "filled", "in_progress", "completed", "cancelled"}


@router.get("/jobs", response_model=list[JobOut])
def list_jobs(
    sector: str | None = None,
    skill_slug: str | None = None,
    locality_id: int | None = None,
    status_filter: str | None = Query(default=None, alias="status"),
    employer_id: int | None = None,
    min_wage: int | None = Query(default=None, ge=0),
    shift: str | None = None,
    search: str | None = None,
    limit: int = Query(default=30, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
) -> list[JobOut]:
    """List daily-wage jobs with search, filter, and pagination for low-end payloads."""
    stmt = (
        select(Job)
        .options(
            selectinload(Job.employer)
            .selectinload(EmployerProfile.account)
            .selectinload(Account.user)
            .selectinload(User.locality),
            selectinload(Job.locality),
            selectinload(Job.required_skills).selectinload(JobSkill.skill),
            selectinload(Job.engagements),
        )
        .order_by(Job.work_date.asc(), Job.id.desc())
    )
    jobs = list(db.scalars(stmt).all())
    q = (search or "").strip().lower()

    results: list[JobOut] = []
    for job in jobs:
        if sector and job.sector != sector:
            continue
        if locality_id is not None and job.locality_id != locality_id:
            continue
        if status_filter and job.status != status_filter:
            continue
        if employer_id is not None and job.employer_id != employer_id:
            continue
        if min_wage is not None and job.daily_wage < min_wage:
            continue
        if shift and job.shift != shift:
            continue
        if skill_slug and not any(js.skill.slug == skill_slug for js in job.required_skills):
            continue
        if q and q not in job.title.lower() and q not in (job.description or "").lower() and q not in job.locality.name.lower():
            continue
        results.append(serialize_job(job))
    return results[offset : offset + limit]


@router.post("/jobs", response_model=JobOut, status_code=status.HTTP_201_CREATED)
def create_job(
    payload: JobCreate,
    request: Request,
    account: Account = Depends(require_roles("employer")),
    db: Session = Depends(get_db),
) -> JobOut:
    """Post a daily-wage job (enforces role='employer' on server)."""
    enforce_rate_limit(request, "create_job")
    employer = account.employer_profile
    if employer is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Employer profile missing for account",
        )
    if db.get(Locality, payload.locality_id) is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Locality {payload.locality_id} not found",
        )

    skill_ids = [item.skill_id for item in payload.skills]
    if len(skill_ids) != len(set(skill_ids)):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Duplicate skill_id entries are not allowed",
        )
    existing_skills = set(
        db.scalars(select(Skill.id).where(Skill.id.in_(skill_ids))).all()
    )
    missing = [sid for sid in skill_ids if sid not in existing_skills]
    if missing:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Unknown skill_id(s): {missing}",
        )

    job = Job(
        employer_id=employer.id,
        title=payload.title.strip(),
        sector=payload.sector,
        description=payload.description,
        daily_wage=payload.daily_wage,
        wage_negotiable=payload.wage_negotiable,
        work_date=payload.work_date,
        duration_days=payload.duration_days,
        shift=payload.shift,
        start_time=payload.start_time,
        hours_per_day=payload.hours_per_day,
        workers_needed=payload.workers_needed,
        locality_id=payload.locality_id,
        status="open",
    )
    db.add(job)
    employer.total_jobs_posted += 1
    db.flush()

    for sk in payload.skills:
        db.add(
            JobSkill(
                job_id=job.id,
                skill_id=sk.skill_id,
                is_mandatory=sk.is_mandatory,
            )
        )

    record_audit(
        db,
        account_id=account.id,
        action="job_posted",
        resource_type="job",
        resource_id=job.id,
        detail=f"Posted daily job '{job.title}'",
    )
    db.commit()
    created_job = fetch_job_or_404(db, job.id)

    eligible, _ = rank_workers_for_job(db, created_job)
    for match in eligible[:3]:
        db.add(
            Notification(
                account_id=match.worker.account_id,
                type="job_recommendation",
                title=f"New {match.explanation.total_score:.0f}% Match: {created_job.title}",
                message=(
                    f"INR {created_job.daily_wage}/day in {created_job.locality.name} "
                    f"({match.explanation.distance_km:.1f} km away)."
                ),
                related_entity_type="job",
                related_entity_id=created_job.id,
            )
        )
    if eligible:
        db.commit()

    return serialize_job(created_job)


@router.get("/jobs/{job_id}", response_model=JobOut)
def get_job(job_id: int, db: Session = Depends(get_db)) -> JobOut:
    return serialize_job(fetch_job_or_404(db, job_id))


@router.patch("/jobs/{job_id}/status", response_model=JobOut)
def update_job_status(
    job_id: int,
    payload: StatusUpdate,
    account: Account = Depends(require_roles("employer")),
    db: Session = Depends(get_db),
) -> JobOut:
    """Update job status (owner-only)."""
    if payload.status not in VALID_JOB_STATUSES:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Invalid job status '{payload.status}'",
        )
    job = fetch_job_or_404(db, job_id)
    if account.employer_profile is None or job.employer_id != account.employer_profile.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only the owning employer can update this job's status",
        )
    job.status = payload.status
    record_audit(
        db,
        account_id=account.id,
        action="job_status_updated",
        resource_type="job",
        resource_id=job.id,
        detail=f"Status set to '{payload.status}'",
    )
    db.commit()
    return serialize_job(fetch_job_or_404(db, job_id))


@router.get("/jobs/{job_id}/recommendations", response_model=JobRecommendationsResponse)
def get_job_worker_recommendations(
    job_id: int,
    use_defaults: bool = False,
    account: Account = Depends(get_current_account),
    db: Session = Depends(get_db),
) -> JobRecommendationsResponse:
    """Return personalized ranked workers for an employer's job (owner-only)."""
    job = fetch_job_or_404(db, job_id)
    if account.role != "employer" or account.employer_profile is None or job.employer_id != account.employer_profile.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only the owning employer can view candidate matches for this job",
        )

    if use_defaults:
        from app.services.matching import default_daily_wage_weights_dict

        weights, hard_filters = default_daily_wage_weights_dict(), {}
    else:
        weights, hard_filters = get_effective_preferences(db, account.id, "daily_wage")

    eligible, excluded = rank_workers_for_job(
        db, job, custom_weights=weights, hard_filters=hard_filters
    )

    db.add(
        RecommendationLog(
            account_id=account.id,
            context="daily_wage",
            target_type="job",
            target_id=job.id,
            ranked_candidate_ids=[item.worker.id for item in eligible[:10]],
            weights_used=weights,
        )
    )
    db.commit()

    engagement_by_worker = {eng.worker_id: eng for eng in job.engagements if eng.worker_id}

    def _to_ranked_worker(item) -> RankedWorkerMatchOut:
        eng = engagement_by_worker.get(item.worker.id)
        return RankedWorkerMatchOut(
            worker=serialize_worker(
                item.worker,
                include_phone=bool(eng and eng.contact_shared),
            ),
            match=item.explanation,
            existing_engagement_id=eng.id if eng else None,
            existing_engagement_status=eng.status if eng else None,
        )

    return JobRecommendationsResponse(
        job=serialize_job(job),
        weights_used=weights,
        eligible_matches=[_to_ranked_worker(item) for item in eligible],
        excluded_candidates=[_to_ranked_worker(item) for item in excluded],
    )


@router.get(
    "/workers/{worker_id}/recommendations",
    response_model=WorkerRecommendationsResponse,
)
def get_worker_job_recommendations(
    worker_id: int,
    sector: str | None = None,
    min_wage: int | None = Query(default=None, ge=0),
    search: str | None = None,
    use_defaults: bool = False,
    account: Account = Depends(require_roles("worker")),
    db: Session = Depends(get_db),
) -> WorkerRecommendationsResponse:
    """Return personalized ranked daily jobs for the owning worker."""
    worker = fetch_worker_or_404(db, worker_id)
    if worker.account_id != account.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You may only fetch personalized recommendations for your own worker account",
        )

    if use_defaults:
        from app.services.matching import default_daily_wage_weights_dict

        weights, hard_filters = default_daily_wage_weights_dict(), {}
    else:
        weights, hard_filters = get_effective_preferences(db, account.id, "daily_wage")

    eligible, excluded = rank_jobs_for_worker(
        db,
        worker,
        custom_weights=weights,
        hard_filters=hard_filters,
        sector=sector,
        min_wage=min_wage,
        search=search,
    )

    db.add(
        RecommendationLog(
            account_id=account.id,
            context="daily_wage",
            target_type="worker",
            target_id=worker.id,
            ranked_candidate_ids=[item.job.id for item in eligible[:10]],
            weights_used=weights,
        )
    )
    db.commit()

    engagements = list(
        db.scalars(
            select(Engagement).where(
                Engagement.opportunity_type == "job",
                Engagement.worker_id == worker.id,
            )
        ).all()
    )
    engagement_by_job = {eng.job_id: eng for eng in engagements if eng.job_id}

    def _to_ranked_job(item) -> RankedJobMatchOut:
        eng = engagement_by_job.get(item.job.id)
        return RankedJobMatchOut(
            job=serialize_job(item.job),
            match=item.explanation,
            existing_engagement_id=eng.id if eng else None,
            existing_engagement_status=eng.status if eng else None,
        )

    return WorkerRecommendationsResponse(
        worker=serialize_worker(worker, include_phone=True),
        weights_used=weights,
        eligible_matches=[_to_ranked_job(item) for item in eligible],
        excluded_jobs=[_to_ranked_job(item) for item in excluded],
    )
