"""Portable SQLAlchemy 2.0 ORM models for the Local Job & Skill Matching Portal."""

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
    """Approximate city junction or ward used for privacy-preserving distance matching."""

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
    """Core user account supporting worker and employer role profiles."""

    __tablename__ = "users"
    __table_args__ = (
        CheckConstraint("role IN ('worker', 'employer')", name="ck_users_role"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    role: Mapped[str] = mapped_column(String(20), nullable=False, index=True)
    phone: Mapped[str] = mapped_column(String(30), nullable=False)
    locality_id: Mapped[int] = mapped_column(ForeignKey("localities.id"), nullable=False)
    preferred_language: Mapped[str] = mapped_column(String(16), default="en", nullable=False)
    is_verified: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)

    locality: Mapped["Locality"] = relationship("Locality")
    worker_profile: Mapped["WorkerProfile | None"] = relationship(
        "WorkerProfile",
        back_populates="user",
        uselist=False,
        cascade="all, delete-orphan",
    )
    employer_profile: Mapped["EmployerProfile | None"] = relationship(
        "EmployerProfile",
        back_populates="user",
        uselist=False,
        cascade="all, delete-orphan",
    )
    notifications: Mapped[list["Notification"]] = relationship(
        "Notification",
        back_populates="user",
        cascade="all, delete-orphan",
    )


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
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        unique=True,
        nullable=False,
    )
    experience_years: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    expected_daily_wage: Mapped[int] = mapped_column(Integer, nullable=False)
    wage_negotiable: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    travel_radius_km: Mapped[float] = mapped_column(Float, default=10.0, nullable=False)
    availability_status: Mapped[str] = mapped_column(
        String(24),
        default="available",
        nullable=False,
    )
    shift_preference: Mapped[str] = mapped_column(
        String(24),
        default="full_day",
        nullable=False,
    )
    available_weekdays: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    completed_jobs_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    avg_rating: Mapped[float | None] = mapped_column(Float, nullable=True)
    bio_note: Mapped[str | None] = mapped_column(String(255), nullable=True)

    user: Mapped["User"] = relationship("User", back_populates="worker_profile")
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
    """Association linking a worker to skills with primary flag and years of experience."""

    __tablename__ = "worker_skills"
    __table_args__ = (
        UniqueConstraint("worker_id", "skill_id", name="uq_worker_skill"),
    )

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
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        unique=True,
        nullable=False,
    )
    employer_type: Mapped[str] = mapped_column(String(30), nullable=False)
    organization_name: Mapped[str | None] = mapped_column(String(140), nullable=True)
    avg_rating: Mapped[float | None] = mapped_column(Float, nullable=True)
    total_jobs_posted: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    user: Mapped["User"] = relationship("User", back_populates="employer_profile")
    jobs: Mapped[list["Job"]] = relationship(
        "Job",
        back_populates="employer",
        cascade="all, delete-orphan",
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
    """Skill requirement attached to a job, distinguishing mandatory vs. preferred."""

    __tablename__ = "job_skills"
    __table_args__ = (
        UniqueConstraint("job_id", "skill_id", name="uq_job_skill"),
    )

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


class Engagement(Base):
    """Application (worker-initiated) or invitation (employer-initiated) for a job."""

    __tablename__ = "engagements"
    __table_args__ = (
        UniqueConstraint("job_id", "worker_id", name="uq_job_worker_engagement"),
        CheckConstraint(
            "initiated_by IN ('worker', 'employer')",
            name="ck_engagement_initiated_by",
        ),
        CheckConstraint(
            "status IN ('pending', 'accepted', 'declined', 'withdrawn', 'completed')",
            name="ck_engagement_status",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    job_id: Mapped[int] = mapped_column(
        ForeignKey("jobs.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    worker_id: Mapped[int] = mapped_column(
        ForeignKey("worker_profiles.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    initiated_by: Mapped[str] = mapped_column(String(20), nullable=False)
    status: Mapped[str] = mapped_column(String(24), default="pending", nullable=False, index=True)
    proposed_wage: Mapped[int | None] = mapped_column(Integer, nullable=True)
    match_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    match_explanation: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    # Contact details stay hidden until consent / acceptance
    contact_shared: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    message: Mapped[str | None] = mapped_column(String(255), nullable=True)
    worker_rating: Mapped[int | None] = mapped_column(Integer, nullable=True)
    employer_rating: Mapped[int | None] = mapped_column(Integer, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
        onupdate=utc_now,
        nullable=False,
    )

    job: Mapped["Job"] = relationship("Job", back_populates="engagements")
    worker: Mapped["WorkerProfile"] = relationship("WorkerProfile", back_populates="engagements")


class Notification(Base):
    """In-app notification for job suggestions, invitations, and status changes."""

    __tablename__ = "notifications"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    type: Mapped[str] = mapped_column(String(40), nullable=False)
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    message: Mapped[str] = mapped_column(String(300), nullable=False)
    related_job_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    related_engagement_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    is_read: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)

    user: Mapped["User"] = relationship("User", back_populates="notifications")


class Report(Base):
    """Safety/dispute report for suspicious job listings or users."""

    __tablename__ = "reports"
    __table_args__ = (
        CheckConstraint("target_type IN ('job', 'user')", name="ck_report_target_type"),
        CheckConstraint("status IN ('open', 'reviewed')", name="ck_report_status"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    reporter_user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )
    target_type: Mapped[str] = mapped_column(String(20), nullable=False)
    target_id: Mapped[int] = mapped_column(Integer, nullable=False)
    reason: Mapped[str] = mapped_column(String(120), nullable=False)
    details: Mapped[str | None] = mapped_column(String(400), nullable=True)
    status: Mapped[str] = mapped_column(String(20), default="open", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
