"""Job listing, creation, and bidirectional explainable matching routes."""

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.api.serializers import (
    fetch_employer_or_404,
    fetch_job_or_404,
    fetch_worker_or_404,
    serialize_job,
    serialize_worker,
)
from app.db.base import get_db
from app.db.models import (
    EmployerProfile,
    Engagement,
    Job,
    JobSkill,
    Locality,
    Notification,
    Skill,
    User,
)
from app.schemas.portal import (
    JobCreate,
    JobOut,
    JobRecommendationsResponse,
    JobStatusUpdate,
    RankedJobMatchOut,
    RankedWorkerMatchOut,
    WorkerRecommendationsResponse,
)
from app.services.matching import rank_jobs_for_worker, rank_workers_for_job


router = APIRouter(tags=["jobs"])


@router.get("/jobs", response_model=list[JobOut])
def list_jobs(
    sector: str | None = None,
    skill_slug: str | None = None,
    locality_id: int | None = None,
    status_filter: str | None = Query(default=None, alias="status"),
    employer_id: int | None = None,
    min_wage: int | None = Query(default=None, ge=0),
    shift: str | None = None,
    db: Session = Depends(get_db),
) -> list[JobOut]:
    """List jobs with optional sector, skill, locality, wage, shift, and status filters."""
    stmt = (
        select(Job)
        .options(
            selectinload(Job.employer)
            .selectinload(EmployerProfile.user)
            .selectinload(User.locality),
            selectinload(Job.locality),
            selectinload(Job.required_skills).selectinload(JobSkill.skill),
            selectinload(Job.engagements),
        )
        .order_by(Job.work_date.asc(), Job.id.desc())
    )
    jobs = list(db.scalars(stmt).all())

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
        results.append(serialize_job(job))
    return results


@router.post("/jobs", response_model=JobOut, status_code=status.HTTP_201_CREATED)
def create_job(payload: JobCreate, db: Session = Depends(get_db)) -> JobOut:
    """Post a new job and automatically notify top eligible matching workers."""
    employer = fetch_employer_or_404(db, payload.employer_id)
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

    db.commit()
    created_job = fetch_job_or_404(db, job.id)

    # Notify top 3 eligible matched workers with an explainable job suggestion.
    eligible, _ = rank_workers_for_job(db, created_job)
    for match in eligible[:3]:
        db.add(
            Notification(
                user_id=match.worker.user_id,
                type="job_recommendation",
                title=f"New {match.explanation.total_score:.0f}% Match: {created_job.title}",
                message=(
                    f"INR {created_job.daily_wage}/day in {created_job.locality.name} "
                    f"({match.explanation.distance_km:.1f} km away)."
                ),
                related_job_id=created_job.id,
            )
        )
    if eligible:
        db.commit()

    return serialize_job(created_job)


@router.get("/jobs/{job_id}", response_model=JobOut)
def get_job(job_id: int, db: Session = Depends(get_db)) -> JobOut:
    """Retrieve details for a single job listing."""
    return serialize_job(fetch_job_or_404(db, job_id))


@router.patch("/jobs/{job_id}/status", response_model=JobOut)
def update_job_status(
    job_id: int,
    payload: JobStatusUpdate,
    db: Session = Depends(get_db),
) -> JobOut:
    """Update job lifecycle status (open, filled, in_progress, completed, cancelled)."""
    job = fetch_job_or_404(db, job_id)
    job.status = payload.status
    db.commit()
    return serialize_job(fetch_job_or_404(db, job_id))


@router.get("/jobs/{job_id}/recommendations", response_model=JobRecommendationsResponse)
def get_job_worker_recommendations(
    job_id: int,
    db: Session = Depends(get_db),
) -> JobRecommendationsResponse:
    """Return ranked eligible workers and excluded diagnostics for a job."""
    job = fetch_job_or_404(db, job_id)
    eligible, excluded = rank_workers_for_job(db, job)

    engagement_by_worker: dict[int, Engagement] = {
        eng.worker_id: eng for eng in job.engagements
    }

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
    db: Session = Depends(get_db),
) -> WorkerRecommendationsResponse:
    """Return ranked eligible open jobs and excluded diagnostics for a worker."""
    worker = fetch_worker_or_404(db, worker_id)
    eligible, excluded = rank_jobs_for_worker(
        db, worker, sector=sector, min_wage=min_wage
    )

    engagements = list(
        db.scalars(
            select(Engagement).where(Engagement.worker_id == worker.id)
        ).all()
    )
    engagement_by_job = {eng.job_id: eng for eng in engagements}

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
        eligible_matches=[_to_ranked_job(item) for item in eligible],
        excluded_jobs=[_to_ranked_job(item) for item in excluded],
    )
