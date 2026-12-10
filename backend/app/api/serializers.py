"""Shared ORM query loaders and privacy-aware Pydantic serializers."""

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.db.models import (
    EmployerProfile,
    Engagement,
    Job,
    JobSkill,
    Locality,
    Notification,
    Report,
    Skill,
    User,
    WorkerProfile,
    WorkerSkill,
)
from app.schemas.portal import (
    EmployerOut,
    EngagementOut,
    JobOut,
    JobSkillOut,
    LocalityOut,
    MatchExplanationOut,
    NotificationOut,
    ReportOut,
    SkillOut,
    WorkerOut,
    WorkerSkillOut,
)


def mask_phone(phone: str) -> str:
    """Mask middle digits of a phone number for privacy before consent."""
    cleaned = phone.strip()
    if len(cleaned) <= 4:
        return "****"
    return f"{cleaned[:3]}-*****-{cleaned[-4:]}"


def serialize_locality(locality: Locality) -> LocalityOut:
    """Serialize a Locality ORM instance."""
    return LocalityOut(
        id=locality.id,
        name=locality.name,
        zone=locality.zone,
        latitude=locality.latitude,
        longitude=locality.longitude,
    )


def serialize_skill(skill: Skill) -> SkillOut:
    """Serialize a Skill ORM instance."""
    return SkillOut(
        id=skill.id,
        slug=skill.slug,
        name=skill.name,
        short_label=skill.short_label,
        sector=skill.sector,
        icon_key=skill.icon_key,
        description=skill.description,
        typical_wage_min=skill.typical_wage_min,
        typical_wage_max=skill.typical_wage_max,
        related_slugs=list(skill.related_slugs or []),
    )


def serialize_worker(worker: WorkerProfile, include_phone: bool = False) -> WorkerOut:
    """Serialize a WorkerProfile, masking raw phone unless consent/self applies."""
    sorted_skills = sorted(
        worker.skills,
        key=lambda ws: (not ws.is_primary, -ws.years_in_skill, ws.skill.name),
    )
    return WorkerOut(
        worker_id=worker.id,
        user_id=worker.user_id,
        name=worker.user.name,
        masked_phone=mask_phone(worker.user.phone),
        phone=worker.user.phone if include_phone else None,
        locality=serialize_locality(worker.user.locality),
        preferred_language=worker.user.preferred_language,
        is_verified=worker.user.is_verified,
        experience_years=worker.experience_years,
        expected_daily_wage=worker.expected_daily_wage,
        wage_negotiable=worker.wage_negotiable,
        travel_radius_km=worker.travel_radius_km,
        availability_status=worker.availability_status,
        shift_preference=worker.shift_preference,
        available_weekdays=list(worker.available_weekdays or []),
        completed_jobs_count=worker.completed_jobs_count,
        avg_rating=worker.avg_rating,
        bio_note=worker.bio_note,
        skills=[
            WorkerSkillOut(
                skill_id=ws.skill_id,
                slug=ws.skill.slug,
                name=ws.skill.name,
                short_label=ws.skill.short_label,
                sector=ws.skill.sector,
                icon_key=ws.skill.icon_key,
                is_primary=ws.is_primary,
                years_in_skill=ws.years_in_skill,
            )
            for ws in sorted_skills
        ],
    )


def serialize_employer(
    employer: EmployerProfile, include_phone: bool = False
) -> EmployerOut:
    """Serialize an EmployerProfile with masked phone by default."""
    return EmployerOut(
        employer_id=employer.id,
        user_id=employer.user_id,
        name=employer.user.name,
        masked_phone=mask_phone(employer.user.phone),
        phone=employer.user.phone if include_phone else None,
        locality=serialize_locality(employer.user.locality),
        preferred_language=employer.user.preferred_language,
        is_verified=employer.user.is_verified,
        employer_type=employer.employer_type,
        organization_name=employer.organization_name,
        avg_rating=employer.avg_rating,
        total_jobs_posted=employer.total_jobs_posted,
    )


def serialize_job(job: Job) -> JobOut:
    """Serialize a Job listing with employer summary and required skills."""
    sorted_skills = sorted(
        job.required_skills,
        key=lambda js: (not js.is_mandatory, js.skill.name),
    )
    return JobOut(
        id=job.id,
        employer_id=job.employer_id,
        employer_user_id=job.employer.user_id,
        employer_name=job.employer.user.name,
        employer_org=job.employer.organization_name,
        employer_type=job.employer.employer_type,
        employer_verified=job.employer.user.is_verified,
        employer_rating=job.employer.avg_rating,
        title=job.title,
        sector=job.sector,
        description=job.description,
        daily_wage=job.daily_wage,
        wage_negotiable=job.wage_negotiable,
        work_date=job.work_date,
        duration_days=job.duration_days,
        shift=job.shift,
        start_time=job.start_time,
        hours_per_day=job.hours_per_day,
        workers_needed=job.workers_needed,
        locality=serialize_locality(job.locality),
        status=job.status,
        required_skills=[
            JobSkillOut(
                skill_id=js.skill_id,
                slug=js.skill.slug,
                name=js.skill.name,
                short_label=js.skill.short_label,
                icon_key=js.skill.icon_key,
                is_mandatory=js.is_mandatory,
            )
            for js in sorted_skills
        ],
        engagement_count=len(job.engagements),
        created_at=job.created_at,
    )


def serialize_engagement(eng: Engagement) -> EngagementOut:
    """Serialize an engagement, unlocking phones only when contact_shared is True."""
    explanation = (
        MatchExplanationOut.model_validate(eng.match_explanation)
        if eng.match_explanation
        else None
    )
    return EngagementOut(
        id=eng.id,
        job_id=eng.job_id,
        job_title=eng.job.title,
        job_status=eng.job.status,
        job_work_date=eng.job.work_date,
        job_daily_wage=eng.job.daily_wage,
        job_locality_name=eng.job.locality.name,
        employer_id=eng.job.employer_id,
        employer_user_id=eng.job.employer.user_id,
        employer_name=eng.job.employer.user.name,
        employer_org=eng.job.employer.organization_name,
        employer_contact_phone=(
            eng.job.employer.user.phone if eng.contact_shared else None
        ),
        worker_id=eng.worker_id,
        worker_user_id=eng.worker.user_id,
        worker_name=eng.worker.user.name,
        worker_locality_name=eng.worker.user.locality.name,
        worker_contact_phone=(
            eng.worker.user.phone if eng.contact_shared else None
        ),
        initiated_by=eng.initiated_by,
        status=eng.status,
        proposed_wage=eng.proposed_wage,
        match_score=eng.match_score,
        match_explanation=explanation,
        contact_shared=eng.contact_shared,
        message=eng.message,
        worker_rating=eng.worker_rating,
        employer_rating=eng.employer_rating,
        created_at=eng.created_at,
        updated_at=eng.updated_at,
    )


def serialize_notification(notification: Notification) -> NotificationOut:
    """Serialize an in-app notification."""
    return NotificationOut(
        id=notification.id,
        user_id=notification.user_id,
        type=notification.type,
        title=notification.title,
        message=notification.message,
        related_job_id=notification.related_job_id,
        related_engagement_id=notification.related_engagement_id,
        is_read=notification.is_read,
        created_at=notification.created_at,
    )


def serialize_report(report: Report) -> ReportOut:
    """Serialize a safety report."""
    return ReportOut(
        id=report.id,
        reporter_user_id=report.reporter_user_id,
        target_type=report.target_type,
        target_id=report.target_id,
        reason=report.reason,
        details=report.details,
        status=report.status,
        created_at=report.created_at,
    )


def fetch_worker_or_404(db: Session, worker_id: int) -> WorkerProfile:
    """Load a WorkerProfile with all matching relations or raise HTTP 404."""
    stmt = (
        select(WorkerProfile)
        .where(WorkerProfile.id == worker_id)
        .options(
            selectinload(WorkerProfile.user).selectinload(User.locality),
            selectinload(WorkerProfile.skills).selectinload(WorkerSkill.skill),
        )
    )
    worker = db.scalar(stmt)
    if worker is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Worker {worker_id} not found",
        )
    return worker


def fetch_employer_or_404(db: Session, employer_id: int) -> EmployerProfile:
    """Load an EmployerProfile with user and locality or raise HTTP 404."""
    stmt = (
        select(EmployerProfile)
        .where(EmployerProfile.id == employer_id)
        .options(selectinload(EmployerProfile.user).selectinload(User.locality))
    )
    employer = db.scalar(stmt)
    if employer is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Employer {employer_id} not found",
        )
    return employer


def fetch_job_or_404(db: Session, job_id: int) -> Job:
    """Load a Job with employer, locality, required skills, and engagements or raise 404."""
    stmt = (
        select(Job)
        .where(Job.id == job_id)
        .options(
            selectinload(Job.employer)
            .selectinload(EmployerProfile.user)
            .selectinload(User.locality),
            selectinload(Job.locality),
            selectinload(Job.required_skills).selectinload(JobSkill.skill),
            selectinload(Job.engagements),
        )
    )
    job = db.scalar(stmt)
    if job is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Job {job_id} not found",
        )
    return job


def fetch_engagement_or_404(db: Session, engagement_id: int) -> Engagement:
    """Load an Engagement with full job and worker context or raise HTTP 404."""
    stmt = (
        select(Engagement)
        .where(Engagement.id == engagement_id)
        .options(
            selectinload(Engagement.job)
            .selectinload(Job.employer)
            .selectinload(EmployerProfile.user),
            selectinload(Engagement.job).selectinload(Job.locality),
            selectinload(Engagement.worker)
            .selectinload(WorkerProfile.user)
            .selectinload(User.locality),
        )
    )
    engagement = db.scalar(stmt)
    if engagement is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Engagement {engagement_id} not found",
        )
    return engagement
