"""RBAC-enforced engagements (jobs & projects), consent-gated phone unlock, and reviews."""

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.api.serializers import (
    fetch_engagement_or_404,
    fetch_job_or_404,
    fetch_professional_or_404,
    fetch_project_or_404,
    fetch_worker_or_404,
    serialize_engagement,
)
from app.core.security import enforce_rate_limit, get_current_account, record_audit
from app.db.base import get_db
from app.db.models import (
    Account,
    ClientProfile,
    EmployerProfile,
    Engagement,
    Job,
    Notification,
    ProfessionalProfile,
    Project,
    Review,
    User,
    UserInteraction,
    WorkerProfile,
)
from app.schemas.portal import EngagementCreate, EngagementOut, EngagementRespond
from app.services.matching import (
    _load_specialization_relations,
    evaluate_professional_project_pair,
    evaluate_worker_job_pair,
)


router = APIRouter(tags=["engagements"])

ALLOWED_TRANSITIONS: dict[str, set[str]] = {
    "pending": {"accepted", "declined", "withdrawn"},
    "accepted": {"completed", "withdrawn"},
    "declined": set(),
    "withdrawn": set(),
    "completed": {"completed"},
}


def _recompute_account_rating(db: Session, reviewee_account: Account) -> None:
    ratings = list(
        db.scalars(
            select(Review.rating).where(
                Review.reviewee_account_id == reviewee_account.id
            )
        ).all()
    )
    if not ratings:
        return
    avg = round(sum(ratings) / len(ratings), 2)
    if reviewee_account.role == "worker" and reviewee_account.worker_profile:
        reviewee_account.worker_profile.avg_rating = avg
    elif reviewee_account.role == "employer" and reviewee_account.employer_profile:
        reviewee_account.employer_profile.avg_rating = avg
    elif reviewee_account.role == "client" and reviewee_account.client_profile:
        reviewee_account.client_profile.avg_rating = avg
    elif reviewee_account.role == "professional" and reviewee_account.professional_profile:
        reviewee_account.professional_profile.avg_rating = avg


@router.get("/engagements", response_model=list[EngagementOut])
def list_my_engagements(
    status_filter: str | None = None,
    account: Account = Depends(get_current_account),
    db: Session = Depends(get_db),
) -> list[EngagementOut]:
    """List engagements scoped strictly to the authenticated role account."""
    stmt = (
        select(Engagement)
        .options(
            selectinload(Engagement.job)
            .selectinload(Job.employer)
            .selectinload(EmployerProfile.account)
            .selectinload(Account.user),
            selectinload(Engagement.job).selectinload(Job.locality),
            selectinload(Engagement.worker)
            .selectinload(WorkerProfile.account)
            .selectinload(Account.user)
            .selectinload(User.locality),
            selectinload(Engagement.project)
            .selectinload(Project.client)
            .selectinload(ClientProfile.account)
            .selectinload(Account.user),
            selectinload(Engagement.project).selectinload(Project.locality),
            selectinload(Engagement.professional)
            .selectinload(ProfessionalProfile.account)
            .selectinload(Account.user)
            .selectinload(User.locality),
            selectinload(Engagement.reviews),
        )
        .order_by(Engagement.updated_at.desc(), Engagement.id.desc())
    )
    all_engs = list(db.scalars(stmt).all())

    results: list[EngagementOut] = []
    for eng in all_engs:
        if status_filter and eng.status != status_filter:
            continue
        is_owner = (
            eng.opportunity_type == "job"
            and eng.job is not None
            and (
                (account.role == "worker" and account.worker_profile and eng.worker_id == account.worker_profile.id)
                or (account.role == "employer" and account.employer_profile and eng.job.employer_id == account.employer_profile.id)
            )
        ) or (
            eng.opportunity_type == "project"
            and eng.project is not None
            and (
                (account.role == "professional" and account.professional_profile and eng.professional_id == account.professional_profile.id)
                or (account.role == "client" and account.client_profile and eng.project.client_id == account.client_profile.id)
            )
        )
        if is_owner:
            results.append(serialize_engagement(eng, viewer_account_id=account.id))
    return results


@router.post(
    "/engagements",
    response_model=EngagementOut,
    status_code=status.HTTP_201_CREATED,
)
def create_engagement(
    payload: EngagementCreate,
    request: Request,
    account: Account = Depends(get_current_account),
    db: Session = Depends(get_db),
) -> EngagementOut:
    """Create a job or project application/invitation enforcing Slide 09 RBAC rules."""
    enforce_rate_limit(request, "create_engagement")

    accepted = list(
        db.scalars(
            select(Engagement)
            .where(Engagement.status.in_(["accepted", "completed"]))
            .options(selectinload(Engagement.job), selectinload(Engagement.project))
        ).all()
    )

    if payload.opportunity_type == "job":
        if account.role not in ("worker", "employer"):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only workers and employers may participate in daily-wage jobs",
            )
        if payload.job_id is None:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="job_id is required for daily-wage engagements",
            )
        job = fetch_job_or_404(db, payload.job_id)
        if job.status != "open":
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Cannot engage because job is '{job.status}'",
            )

        if account.role == "worker":
            assert account.worker_profile is not None
            worker = fetch_worker_or_404(db, account.worker_profile.id)
            initiated_by = "worker"
            interaction_action = "apply"
        else:
            if account.employer_profile is None or job.employer_id != account.employer_profile.id:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Employers can only invite workers to their own jobs",
                )
            if payload.worker_id is None:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail="worker_id is required when inviting a worker",
                )
            worker = fetch_worker_or_404(db, payload.worker_id)
            initiated_by = "employer"
            interaction_action = "invite"

        existing = db.scalar(
            select(Engagement).where(
                Engagement.opportunity_type == "job",
                Engagement.job_id == job.id,
                Engagement.worker_id == worker.id,
            )
        )
        if existing is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"An engagement already exists (status: {existing.status})",
            )

        evaluated = evaluate_worker_job_pair(worker, job, accepted)
        engagement = Engagement(
            opportunity_type="job",
            job_id=job.id,
            worker_id=worker.id,
            initiated_by=initiated_by,
            status="pending",
            proposed_amount=payload.proposed_amount or job.daily_wage,
            match_score=evaluated.explanation.total_score,
            match_explanation=evaluated.explanation.model_dump(),
            contact_shared=False,
            message=payload.message,
        )
        db.add(engagement)
        db.flush()

        recipient_account_id = (
            job.employer.account_id if initiated_by == "worker" else worker.account_id
        )
        notif_title = (
            f"New Application: {worker.account.user.full_name}"
            if initiated_by == "worker"
            else f"Job Invite: {job.title}"
        )
        notif_msg = (
            f"Applied for '{job.title}' (Match {evaluated.explanation.total_score:.0f}%)."
            if initiated_by == "worker"
            else f"Invited at INR {engagement.proposed_amount}/day in {job.locality.name}."
        )
        db.add(
            Notification(
                account_id=recipient_account_id,
                type="application_received" if initiated_by == "worker" else "invitation_received",
                title=notif_title,
                message=notif_msg,
                related_entity_type="job",
                related_entity_id=job.id,
                related_engagement_id=engagement.id,
            )
        )
        db.add(
            UserInteraction(
                account_id=account.id,
                context="daily_wage",
                entity_type="job" if initiated_by == "worker" else "worker",
                entity_id=job.id if initiated_by == "worker" else worker.id,
                action=interaction_action,
            )
        )

    else:
        if account.role not in ("professional", "client"):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only clients and professionals may participate in projects",
            )
        if payload.project_id is None:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="project_id is required for project engagements",
            )
        project = fetch_project_or_404(db, payload.project_id)
        if project.status != "open":
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Cannot engage because project is '{project.status}'",
            )

        if account.role == "professional":
            assert account.professional_profile is not None
            prof = fetch_professional_or_404(db, account.professional_profile.id)
            initiated_by = "professional"
            interaction_action = "apply"
        else:
            if account.client_profile is None or project.client_id != account.client_profile.id:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Clients can only invite professionals to their own projects",
                )
            if payload.professional_id is None:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail="professional_id is required when inviting a professional",
                )
            prof = fetch_professional_or_404(db, payload.professional_id)
            initiated_by = "client"
            interaction_action = "invite"

        existing = db.scalar(
            select(Engagement).where(
                Engagement.opportunity_type == "project",
                Engagement.project_id == project.id,
                Engagement.professional_id == prof.id,
            )
        )
        if existing is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"An engagement already exists (status: {existing.status})",
            )

        spec_relations = _load_specialization_relations()
        evaluated_p = evaluate_professional_project_pair(
            prof, project, accepted, spec_relations
        )
        engagement = Engagement(
            opportunity_type="project",
            project_id=project.id,
            professional_id=prof.id,
            initiated_by=initiated_by,
            status="pending",
            proposed_amount=payload.proposed_amount or prof.expected_fee,
            match_score=evaluated_p.explanation.total_score,
            match_explanation=evaluated_p.explanation.model_dump(),
            contact_shared=False,
            message=payload.message,
        )
        db.add(engagement)
        db.flush()

        recipient_account_id = (
            project.client.account_id
            if initiated_by == "professional"
            else prof.account_id
        )
        notif_title = (
            f"Project Proposal: {prof.account.user.full_name}"
            if initiated_by == "professional"
            else f"Project Invite: {project.title}"
        )
        notif_msg = (
            f"Applied to '{project.title}' (Match {evaluated_p.explanation.total_score:.0f}%)."
            if initiated_by == "professional"
            else f"Invited to '{project.title}' (Budget INR {project.budget_min:,}–{project.budget_max:,})."
        )
        db.add(
            Notification(
                account_id=recipient_account_id,
                type="application_received" if initiated_by == "professional" else "invitation_received",
                title=notif_title,
                message=notif_msg,
                related_entity_type="project",
                related_entity_id=project.id,
                related_engagement_id=engagement.id,
            )
        )
        db.add(
            UserInteraction(
                account_id=account.id,
                context="professional_project",
                entity_type="project" if initiated_by == "professional" else "professional",
                entity_id=project.id if initiated_by == "professional" else prof.id,
                action=interaction_action,
            )
        )

    record_audit(
        db,
        account_id=account.id,
        action="engagement_created",
        resource_type="engagement",
        resource_id=engagement.id,
        detail=f"{initiated_by} created {payload.opportunity_type} engagement",
    )
    db.commit()
    return serialize_engagement(
        fetch_engagement_or_404(db, engagement.id), viewer_account_id=account.id
    )


@router.patch("/engagements/{engagement_id}/respond", response_model=EngagementOut)
def respond_to_engagement(
    engagement_id: int,
    payload: EngagementRespond,
    account: Account = Depends(get_current_account),
    db: Session = Depends(get_db),
) -> EngagementOut:
    """Transition engagement status enforcing participant ownership and review creation."""
    eng = fetch_engagement_or_404(db, engagement_id)

    if eng.opportunity_type == "job" and eng.job and eng.worker:
        owner_account_id = eng.job.employer.account_id
        candidate_account_id = eng.worker.account_id
        entity_title = eng.job.title
        context = "daily_wage"
        entity_type = "job"
        entity_id = eng.job.id
    elif eng.project and eng.professional:
        owner_account_id = eng.project.client.account_id
        candidate_account_id = eng.professional.account_id
        entity_title = eng.project.title
        context = "professional_project"
        entity_type = "project"
        entity_id = eng.project.id
    else:
        raise HTTPException(status_code=500, detail="Corrupt engagement record")

    if account.id not in (owner_account_id, candidate_account_id):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You are not a participant in this engagement",
        )

    initiator_account_id = (
        candidate_account_id
        if eng.initiated_by in ("worker", "professional")
        else owner_account_id
    )
    responder_account_id = (
        owner_account_id
        if initiator_account_id == candidate_account_id
        else candidate_account_id
    )

    if eng.status == "pending":
        if payload.status in ("accepted", "declined") and account.id != responder_account_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only the receiving party can accept or decline a pending request",
            )
        if payload.status == "withdrawn" and account.id != initiator_account_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only the initiating party can withdraw a pending request",
            )

    allowed = ALLOWED_TRANSITIONS.get(eng.status, set())
    if payload.status not in allowed:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Cannot transition engagement from '{eng.status}' to '{payload.status}'",
        )

    previous_status = eng.status
    eng.status = payload.status
    if payload.proposed_amount is not None:
        eng.proposed_amount = payload.proposed_amount

    other_account_id = (
        candidate_account_id if account.id == owner_account_id else owner_account_id
    )

    if payload.status == "accepted" and previous_status != "accepted":
        eng.contact_shared = True
        db.flush()
        if eng.opportunity_type == "job" and eng.job:
            accepted_count = len(
                list(
                    db.scalars(
                        select(Engagement.id).where(
                            Engagement.job_id == eng.job.id,
                            Engagement.status.in_(["accepted", "completed"]),
                        )
                    ).all()
                )
            )
            if accepted_count >= eng.job.workers_needed:
                eng.job.status = "filled"
        elif eng.opportunity_type == "project" and eng.project:
            eng.project.status = "active"

        db.add(
            Notification(
                account_id=other_account_id,
                type="status_changed",
                title=f"Accepted: {entity_title}",
                message="Booking confirmed. Phone contact is now unlocked with consent.",
                related_entity_type=entity_type,
                related_entity_id=entity_id,
                related_engagement_id=eng.id,
            )
        )
        db.add(
            UserInteraction(
                account_id=account.id,
                context=context,
                entity_type=entity_type,
                entity_id=entity_id,
                action="accept",
            )
        )

    elif payload.status in ("declined", "withdrawn") and previous_status in (
        "pending",
        "accepted",
    ):
        eng.contact_shared = False
        db.flush()
        if previous_status == "accepted":
            if eng.opportunity_type == "job" and eng.job and eng.job.status == "filled":
                eng.job.status = "open"
            elif eng.opportunity_type == "project" and eng.project and eng.project.status == "active":
                eng.project.status = "open"
        db.add(
            Notification(
                account_id=other_account_id,
                type="status_changed",
                title=f"Update on {entity_title}",
                message=f"Engagement updated to '{payload.status}'.",
                related_entity_type=entity_type,
                related_entity_id=entity_id,
                related_engagement_id=eng.id,
            )
        )

    elif payload.status == "completed":
        if previous_status != "completed":
            eng.contact_shared = True
            if eng.opportunity_type == "job" and eng.job and eng.worker:
                eng.worker.completed_jobs_count += 1
                db.flush()
                remaining = list(
                    db.scalars(
                        select(Engagement.id).where(
                            Engagement.job_id == eng.job.id,
                            Engagement.status == "accepted",
                        )
                    ).all()
                )
                if not remaining:
                    eng.job.status = "completed"
            elif eng.opportunity_type == "project" and eng.project and eng.professional:
                eng.professional.completed_projects_count += 1
                eng.project.status = "completed"

            db.add(
                Notification(
                    account_id=other_account_id,
                    type="completed",
                    title=f"Completed: {entity_title}",
                    message="Work marked complete and added to track record.",
                    related_entity_type=entity_type,
                    related_entity_id=entity_id,
                    related_engagement_id=eng.id,
                )
            )
            db.add(
                UserInteraction(
                    account_id=account.id,
                    context=context,
                    entity_type=entity_type,
                    entity_id=entity_id,
                    action="complete",
                )
            )

        if payload.rating is not None:
            existing_rev = db.scalar(
                select(Review).where(
                    Review.engagement_id == eng.id,
                    Review.reviewer_account_id == account.id,
                )
            )
            if existing_rev is None:
                db.add(
                    Review(
                        engagement_id=eng.id,
                        reviewer_account_id=account.id,
                        reviewee_account_id=other_account_id,
                        rating=payload.rating,
                        comment=payload.review_comment,
                    )
                )
            else:
                existing_rev.rating = payload.rating
                existing_rev.comment = payload.review_comment
            db.flush()

            reviewee = db.scalar(
                select(Account)
                .where(Account.id == other_account_id)
                .options(
                    selectinload(Account.worker_profile),
                    selectinload(Account.employer_profile),
                    selectinload(Account.client_profile),
                    selectinload(Account.professional_profile),
                )
            )
            if reviewee is not None:
                _recompute_account_rating(db, reviewee)

    record_audit(
        db,
        account_id=account.id,
        action=f"engagement_{payload.status}",
        resource_type="engagement",
        resource_id=eng.id,
    )
    db.commit()
    db.expire_all()
    return serialize_engagement(
        fetch_engagement_or_404(db, eng.id), viewer_account_id=account.id
    )
