"""Portable SQLAlchemy 2.0 ORM models for the multi-role Local Worker marketplace."""

from datetime import date, datetime, timezone
from typing import Any

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


def utc_now() -> datetime:
    """Return timezone-aware UTC timestamp."""
    return datetime.now(timezone.utc)


class Locality(Base):
    """Approximate city junction or ward used for privacy-preserving location matching."""

    __tablename__ = "localities"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    name: Mapped[str] = mapped_column(String(120), unique=True, nullable=False)
    zone: Mapped[str] = mapped_column(String(80), nullable=False)
    latitude: Mapped[float] = mapped_column(Float, nullable=False)
    longitude: Mapped[float] = mapped_column(Float, nullable=False)


class Skill(Base):
    """Shared daily-wage skill taxonomy item grouped by sector."""

    __tablename__ = "skills"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    slug: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    short_label: Mapped[str] = mapped_column(String(60), nullable=False)
    sector: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    icon_key: Mapped[str] = mapped_column(String(64), nullable=False)
    description: Mapped[str] = mapped_column(String(255), nullable=False)
    typical_wage_min: Mapped[int] = mapped_column(Integer, nullable=False)
    typical_wage_max: Mapped[int] = mapped_column(Integer, nullable=False)
    related_slugs: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)


class User(Base):
    """Person-level identity record; a user may own separate role-specific accounts."""

    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    full_name: Mapped[str] = mapped_column(String(120), nullable=False)
    phone: Mapped[str] = mapped_column(String(30), nullable=False)
    locality_id: Mapped[int] = mapped_column(ForeignKey("localities.id"), nullable=False)
    preferred_language: Mapped[str] = mapped_column(String(16), default="en", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)

    locality: Mapped["Locality"] = relationship("Locality")
    accounts: Mapped[list["Account"]] = relationship(
        "Account",
        back_populates="user",
        cascade="all, delete-orphan",
    )


class Account(Base):
    """Role-specific account with isolated credentials, RBAC permissions, and profile."""

    __tablename__ = "accounts"
    __table_args__ = (
        CheckConstraint(
            "role IN ('worker', 'employer', 'client', 'professional')",
            name="ck_accounts_role",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    role: Mapped[str] = mapped_column(String(20), nullable=False, index=True)
    login_identifier: Mapped[str] = mapped_column(String(80), unique=True, nullable=False, index=True)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    is_verified: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)

    user: Mapped["User"] = relationship("User", back_populates="accounts")
    documents: Mapped[list["UserDocument"]] = relationship(
        "UserDocument",
        back_populates="account",
        cascade="all, delete-orphan",
    )
    worker_profile: Mapped["WorkerProfile | None"] = relationship(
        "WorkerProfile",
        back_populates="account",
        uselist=False,
        cascade="all, delete-orphan",
    )
    employer_profile: Mapped["EmployerProfile | None"] = relationship(
        "EmployerProfile",
        back_populates="account",
        uselist=False,
        cascade="all, delete-orphan",
    )
    client_profile: Mapped["ClientProfile | None"] = relationship(
        "ClientProfile",
        back_populates="account",
        uselist=False,
        cascade="all, delete-orphan",
    )
    professional_profile: Mapped["ProfessionalProfile | None"] = relationship(
        "ProfessionalProfile",
        back_populates="account",
        uselist=False,
        cascade="all, delete-orphan",
    )
    preferences: Mapped[list["MatchingPreference"]] = relationship(
        "MatchingPreference",
        back_populates="account",
        cascade="all, delete-orphan",
    )
    notifications: Mapped[list["Notification"]] = relationship(
        "Notification",
        back_populates="account",
        cascade="all, delete-orphan",
    )


class UserDocument(Base):
    """Identity, trade certificate, or professional license submitted for verification."""

    __tablename__ = "user_documents"
    __table_args__ = (
        CheckConstraint(
            "verified_status IN ('pending', 'verified', 'rejected')",
            name="ck_user_doc_status",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    account_id: Mapped[int] = mapped_column(
        ForeignKey("accounts.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    doc_type: Mapped[str] = mapped_column(String(60), nullable=False)
    title: Mapped[str] = mapped_column(String(140), nullable=False)
    reference_number: Mapped[str] = mapped_column(String(80), nullable=False)
    verified_status: Mapped[str] = mapped_column(String(24), default="pending", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)

    account: Mapped["Account"] = relationship("Account", back_populates="documents")


class WorkerProfile(Base):
    """Daily-wage worker attributes used by eligibility checks and weighted ranking."""

    __tablename__ = "worker_profiles"
    __table_args__ = (
        CheckConstraint(
            "availability_status IN ('available', 'busy', 'on_leave')",
            name="ck_worker_availability_status",
        ),
        CheckConstraint(
            "shift_preference IN ('morning', 'afternoon', 'full_day', 'flexible')",
            name="ck_worker_shift_preference",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    account_id: Mapped[int] = mapped_column(
        ForeignKey("accounts.id", ondelete="CASCADE"),
        unique=True,
        nullable=False,
    )
    experience_years: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    expected_daily_wage: Mapped[int] = mapped_column(Integer, nullable=False)
    wage_negotiable: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    travel_radius_km: Mapped[float] = mapped_column(Float, default=10.0, nullable=False)
    availability_status: Mapped[str] = mapped_column(String(24), default="available", nullable=False)
    shift_preference: Mapped[str] = mapped_column(String(24), default="full_day", nullable=False)
    available_weekdays: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    completed_jobs_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    avg_rating: Mapped[float | None] = mapped_column(Float, nullable=True)
    bio_note: Mapped[str | None] = mapped_column(String(255), nullable=True)

    account: Mapped["Account"] = relationship("Account", back_populates="worker_profile")
    skills: Mapped[list["WorkerSkill"]] = relationship(
        "WorkerSkill",
        back_populates="worker",
        cascade="all, delete-orphan",
    )
    engagements: Mapped[list["Engagement"]] = relationship(
        "Engagement",
        back_populates="worker",
        cascade="all, delete-orphan",
    )


class WorkerSkill(Base):
    """Association linking a worker to daily-wage skills with primary flag."""

    __tablename__ = "worker_skills"
    __table_args__ = (UniqueConstraint("worker_id", "skill_id", name="uq_worker_skill"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    worker_id: Mapped[int] = mapped_column(
        ForeignKey("worker_profiles.id", ondelete="CASCADE"),
        nullable=False,
    )
    skill_id: Mapped[int] = mapped_column(
        ForeignKey("skills.id", ondelete="CASCADE"),
        nullable=False,
    )
    is_primary: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    years_in_skill: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)

    worker: Mapped["WorkerProfile"] = relationship("WorkerProfile", back_populates="skills")
    skill: Mapped["Skill"] = relationship("Skill")


class EmployerProfile(Base):
    """Local contractor, household, business, or farm posting daily-wage jobs."""

    __tablename__ = "employer_profiles"
    __table_args__ = (
        CheckConstraint(
            "employer_type IN ('household', 'contractor', 'business', 'farm')",
            name="ck_employer_type",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    account_id: Mapped[int] = mapped_column(
        ForeignKey("accounts.id", ondelete="CASCADE"),
        unique=True,
        nullable=False,
    )
    employer_type: Mapped[str] = mapped_column(String(30), nullable=False)
    organization_name: Mapped[str | None] = mapped_column(String(140), nullable=True)
    avg_rating: Mapped[float | None] = mapped_column(Float, nullable=True)
    total_jobs_posted: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    account: Mapped["Account"] = relationship("Account", back_populates="employer_profile")
    jobs: Mapped[list["Job"]] = relationship(
        "Job",
        back_populates="employer",
        cascade="all, delete-orphan",
    )


class ClientProfile(Base):
    """Project owner posting multi-week professional projects."""

    __tablename__ = "client_profiles"
    __table_args__ = (
        CheckConstraint(
            "client_type IN ('homeowner', 'developer', 'business', 'institution')",
            name="ck_client_type",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    account_id: Mapped[int] = mapped_column(
        ForeignKey("accounts.id", ondelete="CASCADE"),
        unique=True,
        nullable=False,
    )
    client_type: Mapped[str] = mapped_column(String(30), nullable=False)
    organization_name: Mapped[str | None] = mapped_column(String(140), nullable=True)
    avg_rating: Mapped[float | None] = mapped_column(Float, nullable=True)
    total_projects_posted: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    account: Mapped["Account"] = relationship("Account", back_populates="client_profile")
    projects: Mapped[list["Project"]] = relationship(
        "Project",
        back_populates="client",
        cascade="all, delete-orphan",
    )


class ProfessionalProfile(Base):
    """Architect, civil/structural engineer, or licensed contractor profile."""

    __tablename__ = "professional_profiles"
    __table_args__ = (
        CheckConstraint(
            "availability_status IN ('available', 'busy', 'on_leave')",
            name="ck_prof_availability_status",
        ),
        CheckConstraint(
            "fee_unit IN ('per_project', 'daily', 'per_sqft')",
            name="ck_prof_fee_unit",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    account_id: Mapped[int] = mapped_column(
        ForeignKey("accounts.id", ondelete="CASCADE"),
        unique=True,
        nullable=False,
    )
    specialization: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    secondary_specializations: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    qualifications: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    licenses: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    experience_years: Mapped[float] = mapped_column(Float, default=1.0, nullable=False)
    expected_fee: Mapped[int] = mapped_column(Integer, nullable=False)
    fee_unit: Mapped[str] = mapped_column(String(24), default="per_project", nullable=False)
    travel_radius_km: Mapped[float] = mapped_column(Float, default=25.0, nullable=False)
    availability_status: Mapped[str] = mapped_column(String(24), default="available", nullable=False)
    completed_projects_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    avg_rating: Mapped[float | None] = mapped_column(Float, nullable=True)
    bio_note: Mapped[str | None] = mapped_column(String(300), nullable=True)

    account: Mapped["Account"] = relationship("Account", back_populates="professional_profile")
    portfolio_items: Mapped[list["PortfolioItem"]] = relationship(
        "PortfolioItem",
        back_populates="professional",
        cascade="all, delete-orphan",
    )
    engagements: Mapped[list["Engagement"]] = relationship(
        "Engagement",
        back_populates="professional",
        cascade="all, delete-orphan",
    )


class PortfolioItem(Base):
    """Completed project showcase item belonging to a ProfessionalProfile."""

    __tablename__ = "portfolio_items"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    professional_id: Mapped[int] = mapped_column(
        ForeignKey("professional_profiles.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    category: Mapped[str] = mapped_column(String(64), nullable=False)
    location_name: Mapped[str] = mapped_column(String(120), nullable=False)
    completion_year: Mapped[int] = mapped_column(Integer, nullable=False)
    project_value_inr: Mapped[int | None] = mapped_column(Integer, nullable=True)
    summary: Mapped[str] = mapped_column(String(400), nullable=False)

    professional: Mapped["ProfessionalProfile"] = relationship(
        "ProfessionalProfile", back_populates="portfolio_items"
    )


class Job(Base):
    """Short-term or daily-wage job listing posted by a local employer."""

    __tablename__ = "jobs"
    __table_args__ = (
        CheckConstraint(
            "shift IN ('morning', 'afternoon', 'full_day', 'flexible')",
            name="ck_job_shift",
        ),
        CheckConstraint(
            "status IN ('open', 'filled', 'in_progress', 'completed', 'cancelled')",
            name="ck_job_status",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    employer_id: Mapped[int] = mapped_column(
        ForeignKey("employer_profiles.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    sector: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    description: Mapped[str | None] = mapped_column(String(500), nullable=True)
    daily_wage: Mapped[int] = mapped_column(Integer, nullable=False)
    wage_negotiable: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    work_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    duration_days: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    shift: Mapped[str] = mapped_column(String(24), default="full_day", nullable=False)
    start_time: Mapped[str] = mapped_column(String(10), default="08:00", nullable=False)
    hours_per_day: Mapped[float] = mapped_column(Float, default=8.0, nullable=False)
    workers_needed: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    locality_id: Mapped[int] = mapped_column(ForeignKey("localities.id"), nullable=False)
    status: Mapped[str] = mapped_column(String(24), default="open", nullable=False, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)

    employer: Mapped["EmployerProfile"] = relationship("EmployerProfile", back_populates="jobs")
    locality: Mapped["Locality"] = relationship("Locality")
    required_skills: Mapped[list["JobSkill"]] = relationship(
        "JobSkill",
        back_populates="job",
        cascade="all, delete-orphan",
    )
    engagements: Mapped[list["Engagement"]] = relationship(
        "Engagement",
        back_populates="job",
        cascade="all, delete-orphan",
    )


class JobSkill(Base):
    """Skill requirement attached to a daily-wage job."""

    __tablename__ = "job_skills"
    __table_args__ = (UniqueConstraint("job_id", "skill_id", name="uq_job_skill"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    job_id: Mapped[int] = mapped_column(
        ForeignKey("jobs.id", ondelete="CASCADE"),
        nullable=False,
    )
    skill_id: Mapped[int] = mapped_column(
        ForeignKey("skills.id", ondelete="CASCADE"),
        nullable=False,
    )
    is_mandatory: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    job: Mapped["Job"] = relationship("Job", back_populates="required_skills")
    skill: Mapped["Skill"] = relationship("Skill")


class Project(Base):
    """Professional project created by a Client/Project Owner."""

    __tablename__ = "projects"
    __table_args__ = (
        CheckConstraint(
            "status IN ('open', 'active', 'completed', 'cancelled')",
            name="ck_project_status",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    client_id: Mapped[int] = mapped_column(
        ForeignKey("client_profiles.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    title: Mapped[str] = mapped_column(String(180), nullable=False)
    specialization: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    scope_summary: Mapped[str] = mapped_column(String(600), nullable=False)
    budget_min: Mapped[int] = mapped_column(Integer, nullable=False)
    budget_max: Mapped[int] = mapped_column(Integer, nullable=False)
    start_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    duration_weeks: Mapped[int] = mapped_column(Integer, default=4, nullable=False)
    locality_id: Mapped[int] = mapped_column(ForeignKey("localities.id"), nullable=False)
    required_qualifications: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    required_licenses: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    preferred_specializations: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    status: Mapped[str] = mapped_column(String(24), default="open", nullable=False, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)

    client: Mapped["ClientProfile"] = relationship("ClientProfile", back_populates="projects")
    locality: Mapped["Locality"] = relationship("Locality")
    engagements: Mapped[list["Engagement"]] = relationship(
        "Engagement",
        back_populates="project",
        cascade="all, delete-orphan",
    )


class Engagement(Base):
    """Application or invitation for either a daily-wage job or a professional project."""

    __tablename__ = "engagements"
    __table_args__ = (
        CheckConstraint("opportunity_type IN ('job', 'project')", name="ck_eng_opp_type"),
        CheckConstraint(
            "initiated_by IN ('worker', 'employer', 'client', 'professional')",
            name="ck_engagement_initiated_by",
        ),
        CheckConstraint(
            "status IN ('pending', 'accepted', 'declined', 'withdrawn', 'completed')",
            name="ck_engagement_status",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    opportunity_type: Mapped[str] = mapped_column(String(20), default="job", nullable=False, index=True)
    job_id: Mapped[int | None] = mapped_column(
        ForeignKey("jobs.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    project_id: Mapped[int | None] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    worker_id: Mapped[int | None] = mapped_column(
        ForeignKey("worker_profiles.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    professional_id: Mapped[int | None] = mapped_column(
        ForeignKey("professional_profiles.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    initiated_by: Mapped[str] = mapped_column(String(20), nullable=False)
    status: Mapped[str] = mapped_column(String(24), default="pending", nullable=False, index=True)
    proposed_amount: Mapped[int | None] = mapped_column(Integer, nullable=True)
    match_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    match_explanation: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    contact_shared: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    message: Mapped[str | None] = mapped_column(String(300), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False
    )

    job: Mapped["Job | None"] = relationship("Job", back_populates="engagements")
    project: Mapped["Project | None"] = relationship("Project", back_populates="engagements")
    worker: Mapped["WorkerProfile | None"] = relationship("WorkerProfile", back_populates="engagements")
    professional: Mapped["ProfessionalProfile | None"] = relationship(
        "ProfessionalProfile", back_populates="engagements"
    )
    reviews: Mapped[list["Review"]] = relationship(
        "Review",
        back_populates="engagement",
        cascade="all, delete-orphan",
    )


class Review(Base):
    """Engagement-backed review tied to a completed job or project."""

    __tablename__ = "reviews"
    __table_args__ = (
        UniqueConstraint("engagement_id", "reviewer_account_id", name="uq_engagement_reviewer"),
        CheckConstraint("rating BETWEEN 1 AND 5", name="ck_review_rating"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    engagement_id: Mapped[int] = mapped_column(
        ForeignKey("engagements.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    reviewer_account_id: Mapped[int] = mapped_column(
        ForeignKey("accounts.id", ondelete="CASCADE"),
        nullable=False,
    )
    reviewee_account_id: Mapped[int] = mapped_column(
        ForeignKey("accounts.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    rating: Mapped[int] = mapped_column(Integer, nullable=False)
    comment: Mapped[str | None] = mapped_column(String(300), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)

    engagement: Mapped["Engagement"] = relationship("Engagement", back_populates="reviews")


class MatchingPreference(Base):
    """Per-account and per-context matching weights and hard constraint settings."""

    __tablename__ = "matching_preferences"
    __table_args__ = (
        UniqueConstraint("account_id", "context", name="uq_account_matching_context"),
        CheckConstraint(
            "context IN ('daily_wage', 'professional_project')",
            name="ck_pref_context",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    account_id: Mapped[int] = mapped_column(
        ForeignKey("accounts.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    context: Mapped[str] = mapped_column(String(32), nullable=False)
    weights: Mapped[dict[str, float]] = mapped_column(JSON, nullable=False)
    hard_filters: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False
    )

    account: Mapped["Account"] = relationship("Account", back_populates="preferences")


class RecommendationLog(Base):
    """Logged ranking output for evaluation and future ML training pipelines."""

    __tablename__ = "recommendation_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    account_id: Mapped[int] = mapped_column(
        ForeignKey("accounts.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    context: Mapped[str] = mapped_column(String(32), nullable=False)
    target_type: Mapped[str] = mapped_column(String(24), nullable=False)
    target_id: Mapped[int] = mapped_column(Integer, nullable=False)
    ranked_candidate_ids: Mapped[list[int]] = mapped_column(JSON, default=list, nullable=False)
    weights_used: Mapped[dict[str, float]] = mapped_column(JSON, default=dict, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class UserInteraction(Base):
    """Observed marketplace interaction signal (views, clicks, applies, outcomes)."""

    __tablename__ = "user_interactions"
    __table_args__ = (
        CheckConstraint(
            "action IN ('view', 'click', 'apply', 'invite', 'accept', 'complete')",
            name="ck_interaction_action",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    account_id: Mapped[int] = mapped_column(
        ForeignKey("accounts.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    context: Mapped[str] = mapped_column(String(32), nullable=False)
    entity_type: Mapped[str] = mapped_column(String(24), nullable=False)
    entity_id: Mapped[int] = mapped_column(Integer, nullable=False)
    action: Mapped[str] = mapped_column(String(24), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class DemandHistory(Base):
    """Weekly historical demand metrics separated by daily-wage and professional series."""

    __tablename__ = "demand_history"
    __table_args__ = (
        UniqueConstraint(
            "series_type",
            "occupation_key",
            "locality_id",
            "week_start",
            name="uq_demand_week_series",
        ),
        CheckConstraint(
            "series_type IN ('daily_wage', 'professional_project')",
            name="ck_demand_series_type",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    series_type: Mapped[str] = mapped_column(String(24), nullable=False, index=True)
    occupation_key: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    occupation_label: Mapped[str] = mapped_column(String(100), nullable=False)
    locality_id: Mapped[int] = mapped_column(ForeignKey("localities.id"), nullable=False)
    week_start: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    postings_count: Mapped[int] = mapped_column(Integer, nullable=False)
    applications_count: Mapped[int] = mapped_column(Integer, nullable=False)
    completions_count: Mapped[int] = mapped_column(Integer, nullable=False)

    locality: Mapped["Locality"] = relationship("Locality")


class Notification(Base):
    """In-app notification scoped to a role-specific account."""

    __tablename__ = "notifications"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    account_id: Mapped[int] = mapped_column(
        ForeignKey("accounts.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    type: Mapped[str] = mapped_column(String(40), nullable=False)
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    message: Mapped[str] = mapped_column(String(300), nullable=False)
    related_entity_type: Mapped[str | None] = mapped_column(String(24), nullable=True)
    related_entity_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    related_engagement_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    is_read: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)

    account: Mapped["Account"] = relationship("Account", back_populates="notifications")


class Report(Base):
    """Safety or wage/project dispute report."""

    __tablename__ = "reports"
    __table_args__ = (
        CheckConstraint("target_type IN ('job', 'project', 'account')", name="ck_report_target_type"),
        CheckConstraint("status IN ('open', 'reviewed')", name="ck_report_status"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    reporter_account_id: Mapped[int] = mapped_column(
        ForeignKey("accounts.id", ondelete="CASCADE"),
        nullable=False,
    )
    target_type: Mapped[str] = mapped_column(String(24), nullable=False)
    target_id: Mapped[int] = mapped_column(Integer, nullable=False)
    reason: Mapped[str] = mapped_column(String(120), nullable=False)
    details: Mapped[str | None] = mapped_column(String(400), nullable=True)
    status: Mapped[str] = mapped_column(String(20), default="open", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class AuditLog(Base):
    """Security & marketplace action audit trail."""

    __tablename__ = "audit_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    account_id: Mapped[int | None] = mapped_column(
        ForeignKey("accounts.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    action: Mapped[str] = mapped_column(String(64), nullable=False)
    resource_type: Mapped[str] = mapped_column(String(32), nullable=False)
    resource_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    detail: Mapped[str | None] = mapped_column(String(300), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
