"""Role profile listing, updates, and professional portfolio routes with ownership guards."""

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.api.serializers import (
    fetch_client_or_404,
    fetch_employer_or_404,
    fetch_professional_or_404,
    fetch_worker_or_404,
    serialize_client,
    serialize_employer,
    serialize_professional,
    serialize_worker,
)
from app.core.security import get_optional_account, record_audit, require_roles
from app.db.base import get_db
from app.db.models import (
    Account,
    ClientProfile,
    EmployerProfile,
    Locality,
    PortfolioItem,
    ProfessionalProfile,
    Skill,
    User,
    WorkerProfile,
    WorkerSkill,
)
from app.schemas.portal import (
    ClientOut,
    EmployerOut,
    PortfolioItemCreate,
    PortfolioItemOut,
    ProfessionalOut,
    ProfessionalUpdate,
    WorkerOut,
    WorkerSkillInput,
    WorkerUpdate,
)


router = APIRouter(tags=["profiles"])


def _validate_locality(db: Session, locality_id: int) -> None:
    if db.get(Locality, locality_id) is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Locality {locality_id} not found",
        )


def _validate_worker_skills(db: Session, skill_inputs: list[WorkerSkillInput]) -> None:
    skill_ids = [item.skill_id for item in skill_inputs]
    if len(skill_ids) != len(set(skill_ids)):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Duplicate skill_id entries are not allowed",
        )
    existing = set(db.scalars(select(Skill.id).where(Skill.id.in_(skill_ids))).all())
    missing = [sid for sid in skill_ids if sid not in existing]
    if missing:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Unknown skill_id(s): {missing}",
        )


@router.get("/workers", response_model=list[WorkerOut])
def list_workers(
    skill_slug: str | None = None,
    sector: str | None = None,
    locality_id: int | None = None,
    availability_status: str | None = None,
    max_wage: int | None = Query(default=None, ge=0),
    min_experience: float | None = Query(default=None, ge=0.0),
    db: Session = Depends(get_db),
) -> list[WorkerOut]:
    """List workers with optional skill, sector, locality, availability, and wage filters."""
    stmt = (
        select(WorkerProfile)
        .options(
            selectinload(WorkerProfile.account)
            .selectinload(Account.user)
            .selectinload(User.locality),
            selectinload(WorkerProfile.skills).selectinload(WorkerSkill.skill),
        )
        .order_by(WorkerProfile.id)
    )
    workers = list(db.scalars(stmt).all())
    filtered: list[WorkerOut] = []
    for w in workers:
        if locality_id is not None and w.account.user.locality_id != locality_id:
            continue
        if availability_status and w.availability_status != availability_status:
            continue
        if max_wage is not None and w.expected_daily_wage > max_wage:
            continue
        if min_experience is not None and w.experience_years < min_experience:
            continue
        if skill_slug and not any(ws.skill.slug == skill_slug for ws in w.skills):
            continue
        if sector and not any(ws.skill.sector == sector for ws in w.skills):
            continue
        filtered.append(serialize_worker(w, include_phone=False))
    return filtered


@router.get("/workers/{worker_id}", response_model=WorkerOut)
def get_worker(
    worker_id: int,
    viewer: Account | None = Depends(get_optional_account),
    db: Session = Depends(get_db),
) -> WorkerOut:
    """Retrieve a worker profile; raw phone is visible only to the owning account."""
    worker = fetch_worker_or_404(db, worker_id)
    is_owner = viewer is not None and viewer.id == worker.account_id
    return serialize_worker(worker, include_phone=is_owner)


@router.patch("/workers/{worker_id}", response_model=WorkerOut)
def update_worker(
    worker_id: int,
    payload: WorkerUpdate,
    account: Account = Depends(require_roles("worker")),
    db: Session = Depends(get_db),
) -> WorkerOut:
    """Update a worker's profile; enforces role='worker' and record ownership."""
    worker = fetch_worker_or_404(db, worker_id)
    if worker.account_id != account.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You may only modify your own worker profile",
        )

    if payload.locality_id is not None:
        _validate_locality(db, payload.locality_id)
        worker.account.user.locality_id = payload.locality_id
    if payload.full_name is not None:
        worker.account.user.full_name = payload.full_name.strip()

    for field in (
        "experience_years",
        "expected_daily_wage",
        "wage_negotiable",
        "travel_radius_km",
        "availability_status",
        "shift_preference",
        "available_weekdays",
        "bio_note",
    ):
        value = getattr(payload, field)
        if value is not None:
            setattr(worker, field, list(value) if field == "available_weekdays" else value)

    if payload.skills is not None:
        if len(payload.skills) == 0:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Worker must have at least one skill",
            )
        _validate_worker_skills(db, payload.skills)
        worker.skills.clear()
        db.flush()
        has_primary = any(sk.is_primary for sk in payload.skills)
        for idx, sk in enumerate(payload.skills):
            worker.skills.append(
                WorkerSkill(
                    worker_id=worker.id,
                    skill_id=sk.skill_id,
                    is_primary=sk.is_primary or (not has_primary and idx == 0),
                    years_in_skill=sk.years_in_skill,
                )
            )

    record_audit(
        db,
        account_id=account.id,
        action="worker_profile_updated",
        resource_type="worker_profile",
        resource_id=worker.id,
    )
    db.commit()
    return serialize_worker(fetch_worker_or_404(db, worker.id), include_phone=True)


@router.get("/employers", response_model=list[EmployerOut])
def list_employers(db: Session = Depends(get_db)) -> list[EmployerOut]:
    employers = list(
        db.scalars(
            select(EmployerProfile)
            .options(
                selectinload(EmployerProfile.account)
                .selectinload(Account.user)
                .selectinload(User.locality)
            )
            .order_by(EmployerProfile.id)
        ).all()
    )
    return [serialize_employer(emp, include_phone=False) for emp in employers]


@router.get("/employers/{employer_id}", response_model=EmployerOut)
def get_employer(
    employer_id: int,
    viewer: Account | None = Depends(get_optional_account),
    db: Session = Depends(get_db),
) -> EmployerOut:
    employer = fetch_employer_or_404(db, employer_id)
    is_owner = viewer is not None and viewer.id == employer.account_id
    return serialize_employer(employer, include_phone=is_owner)


@router.get("/clients", response_model=list[ClientOut])
def list_clients(db: Session = Depends(get_db)) -> list[ClientOut]:
    clients = list(
        db.scalars(
            select(ClientProfile)
            .options(
                selectinload(ClientProfile.account)
                .selectinload(Account.user)
                .selectinload(User.locality)
            )
            .order_by(ClientProfile.id)
        ).all()
    )
    return [serialize_client(c, include_phone=False) for c in clients]


@router.get("/clients/{client_id}", response_model=ClientOut)
def get_client(
    client_id: int,
    viewer: Account | None = Depends(get_optional_account),
    db: Session = Depends(get_db),
) -> ClientOut:
    client = fetch_client_or_404(db, client_id)
    is_owner = viewer is not None and viewer.id == client.account_id
    return serialize_client(client, include_phone=is_owner)


@router.get("/professionals", response_model=list[ProfessionalOut])
def list_professionals(
    specialization: str | None = None,
    locality_id: int | None = None,
    availability_status: str | None = None,
    db: Session = Depends(get_db),
) -> list[ProfessionalOut]:
    stmt = (
        select(ProfessionalProfile)
        .options(
            selectinload(ProfessionalProfile.account)
            .selectinload(Account.user)
            .selectinload(User.locality),
            selectinload(ProfessionalProfile.portfolio_items),
        )
        .order_by(ProfessionalProfile.id)
    )
    profs = list(db.scalars(stmt).all())
    results: list[ProfessionalOut] = []
    for p in profs:
        if specialization and p.specialization != specialization and specialization not in (p.secondary_specializations or []):
            continue
        if locality_id is not None and p.account.user.locality_id != locality_id:
            continue
        if availability_status and p.availability_status != availability_status:
            continue
        results.append(serialize_professional(p, include_phone=False))
    return results


@router.get("/professionals/{prof_id}", response_model=ProfessionalOut)
def get_professional(
    prof_id: int,
    viewer: Account | None = Depends(get_optional_account),
    db: Session = Depends(get_db),
) -> ProfessionalOut:
    prof = fetch_professional_or_404(db, prof_id)
    is_owner = viewer is not None and viewer.id == prof.account_id
    return serialize_professional(prof, include_phone=is_owner)


@router.patch("/professionals/{prof_id}", response_model=ProfessionalOut)
def update_professional(
    prof_id: int,
    payload: ProfessionalUpdate,
    account: Account = Depends(require_roles("professional")),
    db: Session = Depends(get_db),
) -> ProfessionalOut:
    """Update professional qualifications, licenses, fee, and availability (owner-only)."""
    prof = fetch_professional_or_404(db, prof_id)
    if prof.account_id != account.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You may only modify your own professional profile",
        )
    if payload.locality_id is not None:
        _validate_locality(db, payload.locality_id)
        prof.account.user.locality_id = payload.locality_id
    if payload.full_name is not None:
        prof.account.user.full_name = payload.full_name.strip()

    for field in (
        "specialization",
        "secondary_specializations",
        "qualifications",
        "licenses",
        "experience_years",
        "expected_fee",
        "fee_unit",
        "travel_radius_km",
        "availability_status",
        "bio_note",
    ):
        value = getattr(payload, field)
        if value is not None:
            setattr(prof, field, list(value) if isinstance(value, list) else value)

    record_audit(
        db,
        account_id=account.id,
        action="professional_profile_updated",
        resource_type="professional_profile",
        resource_id=prof.id,
    )
    db.commit()
    return serialize_professional(
        fetch_professional_or_404(db, prof.id), include_phone=True
    )


@router.post(
    "/professionals/{prof_id}/portfolio",
    response_model=PortfolioItemOut,
    status_code=status.HTTP_201_CREATED,
)
def add_portfolio_item(
    prof_id: int,
    payload: PortfolioItemCreate,
    account: Account = Depends(require_roles("professional")),
    db: Session = Depends(get_db),
) -> PortfolioItemOut:
    """Add a completed project showcase item to the professional's own portfolio."""
    prof = fetch_professional_or_404(db, prof_id)
    if prof.account_id != account.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You may only add items to your own portfolio",
        )
    item = PortfolioItem(
        professional_id=prof.id,
        title=payload.title.strip(),
        category=payload.category.strip(),
        location_name=payload.location_name.strip(),
        completion_year=payload.completion_year,
        project_value_inr=payload.project_value_inr,
        summary=payload.summary.strip(),
    )
    db.add(item)
    db.commit()
    db.refresh(item)
    return PortfolioItemOut(
        id=item.id,
        professional_id=item.professional_id,
        title=item.title,
        category=item.category,
        location_name=item.location_name,
        completion_year=item.completion_year,
        project_value_inr=item.project_value_inr,
        summary=item.summary,
    )


@router.delete(
    "/professionals/{prof_id}/portfolio/{item_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_portfolio_item(
    prof_id: int,
    item_id: int,
    account: Account = Depends(require_roles("professional")),
    db: Session = Depends(get_db),
) -> None:
    """Delete a portfolio item belonging to the authenticated professional."""
    prof = fetch_professional_or_404(db, prof_id)
    if prof.account_id != account.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You may only remove items from your own portfolio",
        )
    item = db.get(PortfolioItem, item_id)
    if item is None or item.professional_id != prof.id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Portfolio item {item_id} not found",
        )
    db.delete(item)
    db.commit()
