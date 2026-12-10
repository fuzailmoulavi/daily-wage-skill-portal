"""Worker and Employer registration, listing, and profile management routes."""

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.api.serializers import (
    fetch_employer_or_404,
    fetch_worker_or_404,
    serialize_employer,
    serialize_worker,
)
from app.db.base import get_db
from app.db.models import (
    EmployerProfile,
    Locality,
    Skill,
    User,
    WorkerProfile,
    WorkerSkill,
)
from app.schemas.portal import (
    EmployerCreate,
    EmployerOut,
    WorkerCreate,
    WorkerOut,
    WorkerSkillInput,
    WorkerUpdate,
)


router = APIRouter(tags=["profiles"])


def _validate_locality(db: Session, locality_id: int) -> Locality:
    """Verify locality exists or raise HTTP 404."""
    locality = db.get(Locality, locality_id)
    if locality is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Locality {locality_id} not found",
        )
    return locality


def _validate_skill_ids(db: Session, skill_inputs: list[WorkerSkillInput]) -> None:
    """Verify every supplied skill_id exists and there are no duplicates."""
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
            selectinload(WorkerProfile.user).selectinload(User.locality),
            selectinload(WorkerProfile.skills).selectinload(WorkerSkill.skill),
        )
        .order_by(WorkerProfile.id)
    )
    workers = list(db.scalars(stmt).all())

    filtered: list[WorkerOut] = []
    for w in workers:
        if locality_id is not None and w.user.locality_id != locality_id:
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
    viewer_user_id: int | None = None,
    db: Session = Depends(get_db),
) -> WorkerOut:
    """Retrieve a worker profile; phone is visible only to the worker themselves."""
    worker = fetch_worker_or_404(db, worker_id)
    is_self = viewer_user_id is not None and viewer_user_id == worker.user_id
    return serialize_worker(worker, include_phone=is_self)


@router.post("/workers", response_model=WorkerOut, status_code=status.HTTP_201_CREATED)
def create_worker(payload: WorkerCreate, db: Session = Depends(get_db)) -> WorkerOut:
    """Register a new daily-wage worker profile with skills and availability."""
    _validate_locality(db, payload.locality_id)
    _validate_skill_ids(db, payload.skills)

    user = User(
        name=payload.name.strip(),
        role="worker",
        phone=payload.phone.strip(),
        locality_id=payload.locality_id,
        preferred_language=payload.preferred_language,
        is_verified=False,
    )
    db.add(user)
    db.flush()

    profile = WorkerProfile(
        user_id=user.id,
        experience_years=payload.experience_years,
        expected_daily_wage=payload.expected_daily_wage,
        wage_negotiable=payload.wage_negotiable,
        travel_radius_km=payload.travel_radius_km,
        availability_status=payload.availability_status,
        shift_preference=payload.shift_preference,
        available_weekdays=list(payload.available_weekdays),
        bio_note=payload.bio_note,
    )
    db.add(profile)
    db.flush()

    has_primary = any(sk.is_primary for sk in payload.skills)
    for idx, sk in enumerate(payload.skills):
        db.add(
            WorkerSkill(
                worker_id=profile.id,
                skill_id=sk.skill_id,
                is_primary=sk.is_primary or (not has_primary and idx == 0),
                years_in_skill=sk.years_in_skill,
            )
        )

    db.commit()
    created = fetch_worker_or_404(db, profile.id)
    return serialize_worker(created, include_phone=True)


@router.patch("/workers/{worker_id}", response_model=WorkerOut)
def update_worker(
    worker_id: int,
    payload: WorkerUpdate,
    db: Session = Depends(get_db),
) -> WorkerOut:
    """Update a worker's skills, expected wage, travel radius, or availability."""
    worker = fetch_worker_or_404(db, worker_id)

    if payload.locality_id is not None:
        _validate_locality(db, payload.locality_id)
        worker.user.locality_id = payload.locality_id
    if payload.name is not None:
        worker.user.name = payload.name.strip()

    scalar_fields = (
        "experience_years",
        "expected_daily_wage",
        "wage_negotiable",
        "travel_radius_km",
        "availability_status",
        "shift_preference",
        "available_weekdays",
        "bio_note",
    )
    for field in scalar_fields:
        value = getattr(payload, field)
        if value is not None:
            setattr(worker, field, list(value) if field == "available_weekdays" else value)

    if payload.skills is not None:
        if len(payload.skills) == 0:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Worker must have at least one skill",
            )
        _validate_skill_ids(db, payload.skills)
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

    db.commit()
    refreshed = fetch_worker_or_404(db, worker.id)
    return serialize_worker(refreshed, include_phone=True)


@router.get("/employers", response_model=list[EmployerOut])
def list_employers(db: Session = Depends(get_db)) -> list[EmployerOut]:
    """List local employers."""
    employers = list(
        db.scalars(
            select(EmployerProfile)
            .options(selectinload(EmployerProfile.user).selectinload(User.locality))
            .order_by(EmployerProfile.id)
        ).all()
    )
    return [serialize_employer(emp, include_phone=False) for emp in employers]


@router.get("/employers/{employer_id}", response_model=EmployerOut)
def get_employer(
    employer_id: int,
    viewer_user_id: int | None = None,
    db: Session = Depends(get_db),
) -> EmployerOut:
    """Retrieve an employer profile; phone is visible only to the employer themselves."""
    employer = fetch_employer_or_404(db, employer_id)
    is_self = viewer_user_id is not None and viewer_user_id == employer.user_id
    return serialize_employer(employer, include_phone=is_self)


@router.post(
    "/employers", response_model=EmployerOut, status_code=status.HTTP_201_CREATED
)
def create_employer(
    payload: EmployerCreate, db: Session = Depends(get_db)
) -> EmployerOut:
    """Register a new local employer (household, contractor, business, or farm)."""
    _validate_locality(db, payload.locality_id)

    user = User(
        name=payload.name.strip(),
        role="employer",
        phone=payload.phone.strip(),
        locality_id=payload.locality_id,
        preferred_language=payload.preferred_language,
        is_verified=False,
    )
    db.add(user)
    db.flush()

    employer = EmployerProfile(
        user_id=user.id,
        employer_type=payload.employer_type,
        organization_name=payload.organization_name,
        total_jobs_posted=0,
    )
    db.add(employer)
    db.commit()

    created = fetch_employer_or_404(db, employer.id)
    return serialize_employer(created, include_phone=True)
