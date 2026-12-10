"""Application and invitation lifecycle routes with consent-gated phone unlock."""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.api.serializers import (
    fetch_engagement_or_404,
    fetch_job_or_404,
    fetch_worker_or_404,
    serialize_engagement,
)
from app.db.base import get_db
from app.db.models import (
    EmployerProfile,
    Engagement,
    Job,
    Notification,
    User,
    WorkerProfile,
)
from app.schemas.portal import EngagementCreate, EngagementOut, EngagementRespond
from app.services.matching import evaluate_worker_job_pair


router = APIRouter(tags=["engagements"])

ALLOWED_TRANSITIONS: dict[str, set[str]] = {
    "pending": {"accepted", "declined", "withdrawn"},
    "accepted": {"completed", "withdrawn"},
    "declined": set(),
    "withdrawn": set(),
    "completed": {"completed"},  # Allows posting/updating post-job rating
}


def _recompute_ratings(db: Session, worker_id: int, employer_id: int) -> None:
    """Recalculate worker and employer average ratings from completed engagements."""
    worker_ratings = list(
        db.scalars(
            select(Engagement.worker_rating).where(
                Engagement.worker_id == worker_id,
                Engagement.worker_rating.is_not(None),
            )
        ).all()
    )
    if worker_ratings:
        worker = db.get(WorkerProfile, worker_id)
        if worker is not None:
            worker.avg_rating = round(sum(worker_ratings) / len(worker_ratings), 2)

    employer_ratings = list(
        db.scalars(
            select(Engagement.employer_rating)
            .join(Job, Engagement.job_id == Job.id)
            .where(
                Job.employer_id == employer_id,
                Engagement.employer_rating.is_not(None),
            )
        ).all()
    )
    if employer_ratings:
        employer = db.get(EmployerProfile, employer_id)
        if employer is not None:
            employer.avg_rating = round(sum(employer_ratings) / len(employer_ratings), 2)


@router.get("/engagements", response_model=list[EngagementOut])
def list_engagements(
    worker_id: int | None = None,
    employer_id: int | None = None,
    job_id: int | None = None,
    status_filter: str | None = None,
    db: Session = Depends(get_db),
) -> list[EngagementOut]:
    """List applications and invitations filtered by worker, employer, job, or status."""
    stmt = (
        select(Engagement)
        .options(
            selectinload(Engagement.job)
            .selectinload(Job.employer)
            .selectinload(EmployerProfile.user),
            selectinload(Engagement.job).selectinload(Job.locality),
            selectinload(Engagement.worker)
            .selectinload(WorkerProfile.user)
            .selectinload(User.locality),
        )
        .order_by(Engagement.updated_at.desc(), Engagement.id.desc())
    )
    engagements = list(db.scalars(stmt).all())

    results: list[EngagementOut] = []
    for eng in engagements:
        if worker_id is not None and eng.worker_id != worker_id:
            continue
        if employer_id is not None and eng.job.employer_id != employer_id:
            continue
        if job_id is not None and eng.job_id != job_id:
            continue
        if status_filter and eng.status != status_filter:
            continue
        results.append(serialize_engagement(eng))
    return results


@router.post(
    "/engagements",
    response_model=EngagementOut,
    status_code=status.HTTP_201_CREATED,
)
def create_engagement(
    payload: EngagementCreate, db: Session = Depends(get_db)
) -> EngagementOut:
    """Create a worker job application or employer invitation with match snapshot."""
    job = fetch_job_or_404(db, payload.job_id)
    worker = fetch_worker_or_404(db, payload.worker_id)

    if job.status != "open":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Cannot apply or invite because job is '{job.status}'",
        )

    existing = db.scalar(
        select(Engagement).where(
            Engagement.job_id == job.id,
            Engagement.worker_id == worker.id,
        )
    )
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"An engagement already exists (status: {existing.status})",
        )

    accepted = list(
        db.scalars(
            select(Engagement)
            .where(Engagement.status.in_(["accepted", "completed"]))
            .options(selectinload(Engagement.job))
        ).all()
    )
    evaluated = evaluate_worker_job_pair(worker, job, accepted)

    engagement = Engagement(
        job_id=job.id,
        worker_id=worker.id,
        initiated_by=payload.initiated_by,
        status="pending",
        proposed_wage=payload.proposed_wage or job.daily_wage,
        match_score=evaluated.explanation.total_score,
        match_explanation=evaluated.explanation.model_dump(),
        contact_shared=False,
        message=payload.message,
    )
    db.add(engagement)
    db.flush()

    if payload.initiated_by == "worker":
        db.add(
            Notification(
                user_id=job.employer.user_id,
                type="application_received",
                title=f"New Application: {worker.user.name}",
                message=(
                    f"{worker.user.name} applied for '{job.title}' "
                    f"(Match {evaluated.explanation.total_score:.0f}%)."
                ),
                related_job_id=job.id,
                related_engagement_id=engagement.id,
            )
        )
    else:
        db.add(
            Notification(
                user_id=worker.user_id,
                type="invitation_received",
                title=f"Job Invite: {job.title}",
                message=(
                    f"{job.employer.organization_name or job.employer.user.name} invited you "
                    f"at INR {engagement.proposed_wage}/day in {job.locality.name}."
                ),
                related_job_id=job.id,
                related_engagement_id=engagement.id,
            )
        )

    db.commit()
    return serialize_engagement(fetch_engagement_or_404(db, engagement.id))


@router.patch("/engagements/{engagement_id}/respond", response_model=EngagementOut)
def respond_to_engagement(
    engagement_id: int,
    payload: EngagementRespond,
    db: Session = Depends(get_db),
) -> EngagementOut:
    """Update engagement status (accept, decline, withdraw, complete) and optional ratings."""
    eng = fetch_engagement_or_404(db, engagement_id)
    allowed = ALLOWED_TRANSITIONS.get(eng.status, set())
    if payload.status not in allowed:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Cannot transition engagement from '{eng.status}' to '{payload.status}'",
        )

    previous_status = eng.status
    eng.status = payload.status
    if payload.proposed_wage is not None:
        eng.proposed_wage = payload.proposed_wage

    if payload.status == "accepted" and previous_status != "accepted":
        # Consent-based contact sharing activates once both sides agree.
        eng.contact_shared = True
        db.flush()
        accepted_count = len(
            list(
                db.scalars(
                    select(Engagement.id).where(
                        Engagement.job_id == eng.job_id,
                        Engagement.status.in_(["accepted", "completed"]),
                    )
                ).all()
            )
        )
        if accepted_count >= eng.job.workers_needed:
            eng.job.status = "filled"

        recipient_user_id = (
            eng.worker.user_id
            if eng.initiated_by == "worker"
            else eng.job.employer.user_id
        )
        db.add(
            Notification(
                user_id=recipient_user_id,
                type="status_changed",
                title=f"Booking Accepted: {eng.job.title}",
                message="Booking confirmed. Contact phone numbers are now shared.",
                related_job_id=eng.job_id,
                related_engagement_id=eng.id,
            )
        )

    elif payload.status in ("declined", "withdrawn") and previous_status in (
        "pending",
        "accepted",
    ):
        eng.contact_shared = False
        db.flush()
        if previous_status == "accepted" and eng.job.status == "filled":
            remaining_filled = len(
                list(
                    db.scalars(
                        select(Engagement.id).where(
                            Engagement.job_id == eng.job_id,
                            Engagement.status.in_(["accepted", "completed"]),
                        )
                    ).all()
                )
            )
            if remaining_filled < eng.job.workers_needed:
                eng.job.status = "open"

        recipient_user_id = (
            eng.worker.user_id
            if eng.initiated_by == "worker"
            else eng.job.employer.user_id
        )
        db.add(
            Notification(
                user_id=recipient_user_id,
                type="status_changed",
                title=f"Update on {eng.job.title}",
                message=f"Request status updated to '{payload.status}'.",
                related_job_id=eng.job_id,
                related_engagement_id=eng.id,
            )
        )

    elif payload.status == "completed":
        if previous_status != "completed":
            eng.worker.completed_jobs_count += 1
            eng.contact_shared = True
            db.flush()
            remaining_active = list(
                db.scalars(
                    select(Engagement.id).where(
                        Engagement.job_id == eng.job_id,
                        Engagement.status == "accepted",
                    )
                ).all()
            )
            if not remaining_active:
                eng.job.status = "completed"
            db.add(
                Notification(
                    user_id=eng.worker.user_id,
                    type="job_completed",
                    title=f"Job Completed: {eng.job.title}",
                    message="Job marked complete and added to your local work record.",
                    related_job_id=eng.job_id,
                    related_engagement_id=eng.id,
                )
            )

        if payload.worker_rating is not None:
            eng.worker_rating = payload.worker_rating
        if payload.employer_rating is not None:
            eng.employer_rating = payload.employer_rating
        db.flush()
        _recompute_ratings(db, eng.worker_id, eng.job.employer_id)

    db.commit()
    return serialize_engagement(fetch_engagement_or_404(db, eng.id))
