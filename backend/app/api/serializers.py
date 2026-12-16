"""Shared ORM query loaders and privacy-aware Pydantic serializers."""

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.db.models import (
    Account,
    ClientProfile,
    EmployerProfile,
    Engagement,
    Job,
    JobSkill,
    Locality,
    Notification,
    ProfessionalProfile,
    Project,
    Report,
    Skill,
    User,
    UserDocument,
    WorkerProfile,
    WorkerSkill,
)
from app.schemas.portal import (
    AccountSummaryOut,
    ClientOut,
    DocumentOut,
    EmployerOut,
    EngagementOut,
    JobOut,
    JobSkillOut,
    LocalityOut,
    MatchExplanationOut,
    NotificationOut,
    PortfolioItemOut,
    ProfessionalOut,
    ProjectOut,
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


def get_profile_id_for_account(account: Account) -> int:
    """Resolve role-specific profile primary key for an Account."""
    if account.role == "worker" and account.worker_profile:
        return account.worker_profile.id
    if account.role == "employer" and account.employer_profile:
        return account.employer_profile.id
    if account.role == "client" and account.client_profile:
        return account.client_profile.id
    if account.role == "professional" and account.professional_profile:
        return account.professional_profile.id
    return 0


def serialize_account_summary(
    account: Account, include_phone: bool = False
) -> AccountSummaryOut:
    """Serialize an Account summary for auth/session responses."""
    return AccountSummaryOut(
        account_id=account.id,
        user_id=account.user_id,
        role=account.role,
        login_identifier=account.login_identifier,
        full_name=account.user.full_name,
        masked_phone=mask_phone(account.user.phone),
        phone=account.user.phone if include_phone else None,
        locality=serialize_locality(account.user.locality),
        is_verified=account.is_verified,
        profile_id=get_profile_id_for_account(account),
    )


def serialize_document(doc: UserDocument) -> DocumentOut:
    """Serialize a verification document record."""
    return DocumentOut(
        id=doc.id,
        account_id=doc.account_id,
        doc_type=doc.doc_type,
        title=doc.title,
        reference_number=doc.reference_number,
        verified_status=doc.verified_status,
        created_at=doc.created_at,
    )


def serialize_worker(worker: WorkerProfile, include_phone: bool = False) -> WorkerOut:
    """Serialize a WorkerProfile, hiding raw phone unless permitted."""
    sorted_skills = sorted(
        worker.skills,
        key=lambda ws: (not ws.is_primary, -ws.years_in_skill, ws.skill.name),
    )
    user = worker.account.user
    return WorkerOut(
        worker_id=worker.id,
        account_id=worker.account_id,
        user_id=user.id,
        name=user.full_name,
        masked_phone=mask_phone(user.phone),
        phone=user.phone if include_phone else None,
        locality=serialize_locality(user.locality),
        is_verified=worker.account.is_verified,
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
    """Serialize an EmployerProfile."""
    user = employer.account.user
    return EmployerOut(
        employer_id=employer.id,
        account_id=employer.account_id,
        user_id=user.id,
        name=user.full_name,
        masked_phone=mask_phone(user.phone),
        phone=user.phone if include_phone else None,
        locality=serialize_locality(user.locality),
        is_verified=employer.account.is_verified,
        employer_type=employer.employer_type,
        organization_name=employer.organization_name,
        avg_rating=employer.avg_rating,
        total_jobs_posted=employer.total_jobs_posted,
    )


def serialize_client(client: ClientProfile, include_phone: bool = False) -> ClientOut:
    """Serialize a ClientProfile."""
    user = client.account.user
    return ClientOut(
        client_id=client.id,
        account_id=client.account_id,
        user_id=user.id,
        name=user.full_name,
        masked_phone=mask_phone(user.phone),
        phone=user.phone if include_phone else None,
        locality=serialize_locality(user.locality),
        is_verified=client.account.is_verified,
        client_type=client.client_type,
        organization_name=client.organization_name,
        avg_rating=client.avg_rating,
        total_projects_posted=client.total_projects_posted,
    )


def serialize_professional(
    prof: ProfessionalProfile, include_phone: bool = False
) -> ProfessionalOut:
    """Serialize a ProfessionalProfile with portfolio items."""
    user = prof.account.user
    items = sorted(prof.portfolio_items, key=lambda it: -it.completion_year)
    return ProfessionalOut(
        professional_id=prof.id,
        account_id=prof.account_id,
        user_id=user.id,
        name=user.full_name,
        masked_phone=mask_phone(user.phone),
        phone=user.phone if include_phone else None,
        locality=serialize_locality(user.locality),
        is_verified=prof.account.is_verified,
        specialization=prof.specialization,
        secondary_specializations=list(prof.secondary_specializations or []),
        qualifications=list(prof.qualifications or []),
        licenses=list(prof.licenses or []),
        experience_years=prof.experience_years,
        expected_fee=prof.expected_fee,
        fee_unit=prof.fee_unit,
        travel_radius_km=prof.travel_radius_km,
        availability_status=prof.availability_status,
        completed_projects_count=prof.completed_projects_count,
        avg_rating=prof.avg_rating,
        bio_note=prof.bio_note,
        portfolio_items=[
            PortfolioItemOut(
                id=it.id,
                professional_id=it.professional_id,
                title=it.title,
                category=it.category,
                location_name=it.location_name,
                completion_year=it.completion_year,
                project_value_inr=it.project_value_inr,
                summary=it.summary,
            )
            for it in items
        ],
    )


def serialize_job(job: Job) -> JobOut:
    """Serialize a daily-wage Job listing."""
    sorted_skills = sorted(
        job.required_skills,
        key=lambda js: (not js.is_mandatory, js.skill.name),
    )
    emp_user = job.employer.account.user
    return JobOut(
        id=job.id,
        employer_id=job.employer_id,
        employer_account_id=job.employer.account_id,
        employer_name=emp_user.full_name,
        employer_org=job.employer.organization_name,
        employer_type=job.employer.employer_type,
        employer_verified=job.employer.account.is_verified,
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


def serialize_project(project: Project) -> ProjectOut:
    """Serialize a professional Project listing."""
    cli_user = project.client.account.user
    return ProjectOut(
        id=project.id,
        client_id=project.client_id,
        client_account_id=project.client.account_id,
        client_name=cli_user.full_name,
        client_org=project.client.organization_name,
        client_type=project.client.client_type,
        client_verified=project.client.account.is_verified,
        client_rating=project.client.avg_rating,
        title=project.title,
        specialization=project.specialization,
        scope_summary=project.scope_summary,
        budget_min=project.budget_min,
        budget_max=project.budget_max,
        start_date=project.start_date,
        duration_weeks=project.duration_weeks,
        locality=serialize_locality(project.locality),
        required_qualifications=list(project.required_qualifications or []),
        required_licenses=list(project.required_licenses or []),
        preferred_specializations=list(project.preferred_specializations or []),
        status=project.status,
        engagement_count=len(project.engagements),
        created_at=project.created_at,
    )


def serialize_engagement(
    eng: Engagement, viewer_account_id: int | None = None
) -> EngagementOut:
    """Serialize a job or project engagement, unlocking phones only on contact_shared."""
    explanation = (
        MatchExplanationOut.model_validate(eng.match_explanation)
        if eng.match_explanation
        else None
    )
    my_review_submitted = (
        any(r.reviewer_account_id == viewer_account_id for r in eng.reviews)
        if viewer_account_id is not None
        else False
    )

    if eng.opportunity_type == "job" and eng.job and eng.worker:
        owner_account = eng.job.employer.account
        cand_account = eng.worker.account
        return EngagementOut(
            id=eng.id,
            opportunity_type="job",
            opportunity_id=eng.job.id,
            opportunity_title=eng.job.title,
            opportunity_status=eng.job.status,
            opportunity_date=eng.job.work_date,
            opportunity_budget_label=f"INR {eng.proposed_amount or eng.job.daily_wage}/day",
            locality_name=eng.job.locality.name,
            owner_account_id=owner_account.id,
            owner_name=owner_account.user.full_name,
            owner_org=eng.job.employer.organization_name,
            owner_contact_phone=(
                owner_account.user.phone if eng.contact_shared else None
            ),
            candidate_account_id=cand_account.id,
            candidate_name=cand_account.user.full_name,
            candidate_locality_name=cand_account.user.locality.name,
            candidate_contact_phone=(
                cand_account.user.phone if eng.contact_shared else None
            ),
            initiated_by=eng.initiated_by,
            status=eng.status,
            proposed_amount=eng.proposed_amount,
            match_score=eng.match_score,
            match_explanation=explanation,
            contact_shared=eng.contact_shared,
            message=eng.message,
            my_review_submitted=my_review_submitted,
            created_at=eng.created_at,
            updated_at=eng.updated_at,
        )

    assert eng.project is not None and eng.professional is not None
    owner_account = eng.project.client.account
    cand_account = eng.professional.account
    return EngagementOut(
        id=eng.id,
        opportunity_type="project",
        opportunity_id=eng.project.id,
        opportunity_title=eng.project.title,
        opportunity_status=eng.project.status,
        opportunity_date=eng.project.start_date,
        opportunity_budget_label=f"INR {eng.proposed_amount or eng.project.budget_max:,}",
        locality_name=eng.project.locality.name,
        owner_account_id=owner_account.id,
        owner_name=owner_account.user.full_name,
        owner_org=eng.project.client.organization_name,
        owner_contact_phone=(
            owner_account.user.phone if eng.contact_shared else None
        ),
        candidate_account_id=cand_account.id,
        candidate_name=cand_account.user.full_name,
        candidate_locality_name=cand_account.user.locality.name,
        candidate_contact_phone=(
            cand_account.user.phone if eng.contact_shared else None
        ),
        initiated_by=eng.initiated_by,
        status=eng.status,
        proposed_amount=eng.proposed_amount,
        match_score=eng.match_score,
        match_explanation=explanation,
        contact_shared=eng.contact_shared,
        message=eng.message,
        my_review_submitted=my_review_submitted,
        created_at=eng.created_at,
        updated_at=eng.updated_at,
    )


def serialize_notification(notification: Notification) -> NotificationOut:
    """Serialize an in-app notification."""
    return NotificationOut(
        id=notification.id,
        account_id=notification.account_id,
        type=notification.type,
        title=notification.title,
        message=notification.message,
        related_entity_type=notification.related_entity_type,
        related_entity_id=notification.related_entity_id,
        related_engagement_id=notification.related_engagement_id,
        is_read=notification.is_read,
        created_at=notification.created_at,
    )


def serialize_report(report: Report) -> ReportOut:
    """Serialize a safety report."""
    return ReportOut(
        id=report.id,
        reporter_account_id=report.reporter_account_id,
        target_type=report.target_type,
        target_id=report.target_id,
        reason=report.reason,
        details=report.details,
        status=report.status,
        created_at=report.created_at,
    )


def fetch_worker_or_404(db: Session, worker_id: int) -> WorkerProfile:
    """Load WorkerProfile with account, user, locality, and skills or raise 404."""
    stmt = (
        select(WorkerProfile)
        .where(WorkerProfile.id == worker_id)
        .options(
            selectinload(WorkerProfile.account)
            .selectinload(Account.user)
            .selectinload(User.locality),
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
    """Load EmployerProfile with account, user, and locality or raise 404."""
    stmt = (
        select(EmployerProfile)
        .where(EmployerProfile.id == employer_id)
        .options(
            selectinload(EmployerProfile.account)
            .selectinload(Account.user)
            .selectinload(User.locality)
        )
    )
    employer = db.scalar(stmt)
    if employer is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Employer {employer_id} not found",
        )
    return employer


def fetch_client_or_404(db: Session, client_id: int) -> ClientProfile:
    """Load ClientProfile with account, user, and locality or raise 404."""
    stmt = (
        select(ClientProfile)
        .where(ClientProfile.id == client_id)
        .options(
            selectinload(ClientProfile.account)
            .selectinload(Account.user)
            .selectinload(User.locality)
        )
    )
    client = db.scalar(stmt)
    if client is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Client {client_id} not found",
        )
    return client


def fetch_professional_or_404(db: Session, prof_id: int) -> ProfessionalProfile:
    """Load ProfessionalProfile with account, user, locality, and portfolio or raise 404."""
    stmt = (
        select(ProfessionalProfile)
        .where(ProfessionalProfile.id == prof_id)
        .options(
            selectinload(ProfessionalProfile.account)
            .selectinload(Account.user)
            .selectinload(User.locality),
            selectinload(ProfessionalProfile.portfolio_items),
        )
    )
    prof = db.scalar(stmt)
    if prof is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Professional {prof_id} not found",
        )
    return prof


def fetch_job_or_404(db: Session, job_id: int) -> Job:
    """Load Job with employer, locality, required skills, and engagements or raise 404."""
    stmt = (
        select(Job)
        .where(Job.id == job_id)
        .options(
            selectinload(Job.employer)
            .selectinload(EmployerProfile.account)
            .selectinload(Account.user)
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


def fetch_project_or_404(db: Session, project_id: int) -> Project:
    """Load Project with client, locality, and engagements or raise 404."""
    stmt = (
        select(Project)
        .where(Project.id == project_id)
        .options(
            selectinload(Project.client)
            .selectinload(ClientProfile.account)
            .selectinload(Account.user)
            .selectinload(User.locality),
            selectinload(Project.locality),
            selectinload(Project.engagements),
        )
    )
    project = db.scalar(stmt)
    if project is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Project {project_id} not found",
        )
    return project


def fetch_engagement_or_404(db: Session, engagement_id: int) -> Engagement:
    """Load Engagement with full job/project and worker/professional context or raise 404."""
    stmt = (
        select(Engagement)
        .where(Engagement.id == engagement_id)
        .options(
            selectinload(Engagement.job)
            .selectinload(Job.employer)
            .selectinload(EmployerProfile.account)
            .selectinload(Account.user)
            .selectinload(User.locality),
            selectinload(Engagement.job).selectinload(Job.locality),
            selectinload(Engagement.worker)
            .selectinload(WorkerProfile.account)
            .selectinload(Account.user)
            .selectinload(User.locality),
            selectinload(Engagement.project)
            .selectinload(Project.client)
            .selectinload(ClientProfile.account)
            .selectinload(Account.user)
            .selectinload(User.locality),
            selectinload(Engagement.project).selectinload(Project.locality),
            selectinload(Engagement.professional)
            .selectinload(ProfessionalProfile.account)
            .selectinload(Account.user)
            .selectinload(User.locality),
            selectinload(Engagement.reviews),
        )
    )
    engagement = db.scalar(stmt.execution_options(populate_existing=True))
    if engagement is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Engagement {engagement_id} not found",
        )
    return engagement
