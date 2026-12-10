"""Pydantic v2 schemas covering taxonomy, profiles, jobs, matching, engagements, and evaluation."""

from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, Field


RoleType = Literal["worker", "employer"]
AvailabilityStatus = Literal["available", "busy", "on_leave"]
ShiftType = Literal["morning", "afternoon", "full_day", "flexible"]
EmployerType = Literal["household", "contractor", "business", "farm"]
JobStatus = Literal["open", "filled", "in_progress", "completed", "cancelled"]
EngagementStatus = Literal["pending", "accepted", "declined", "withdrawn", "completed"]
InitiatedByType = Literal["worker", "employer"]
WeekdayType = Literal["mon", "tue", "wed", "thu", "fri", "sat", "sun"]


class LocalityOut(BaseModel):
    """Approximate city locality or junction."""

    id: int
    name: str
    zone: str
    latitude: float
    longitude: float


class SkillOut(BaseModel):
    """Shared skill taxonomy item."""

    id: int
    slug: str
    name: str
    short_label: str
    sector: str
    icon_key: str
    description: str
    typical_wage_min: int
    typical_wage_max: int
    related_slugs: list[str]


class SectorOut(BaseModel):
    """Occupation sector metadata."""

    slug: str
    name: str
    icon_key: str
    description: str


class TaxonomyOut(BaseModel):
    """Combined sectors and skills catalog."""

    sectors: list[SectorOut]
    skills: list[SkillOut]


class WorkerSkillInput(BaseModel):
    """Skill assignment when creating or updating a worker profile."""

    skill_id: int
    is_primary: bool = False
    years_in_skill: float = Field(default=1.0, ge=0.0, le=60.0)


class WorkerSkillOut(BaseModel):
    """Serialized skill attached to a worker profile."""

    skill_id: int
    slug: str
    name: str
    short_label: str
    sector: str
    icon_key: str
    is_primary: bool
    years_in_skill: float


class WorkerCreate(BaseModel):
    """Registration payload for creating a new daily-wage worker."""

    name: str = Field(min_length=2, max_length=120)
    phone: str = Field(min_length=6, max_length=30)
    locality_id: int
    preferred_language: str = Field(default="en", max_length=16)
    experience_years: float = Field(default=1.0, ge=0.0, le=60.0)
    expected_daily_wage: int = Field(ge=100, le=10000)
    wage_negotiable: bool = True
    travel_radius_km: float = Field(default=10.0, ge=1.0, le=100.0)
    availability_status: AvailabilityStatus = "available"
    shift_preference: ShiftType = "full_day"
    available_weekdays: list[WeekdayType] = Field(
        default_factory=lambda: ["mon", "tue", "wed", "thu", "fri", "sat"]
    )
    bio_note: str | None = Field(default=None, max_length=255)
    skills: list[WorkerSkillInput] = Field(min_length=1)


class WorkerUpdate(BaseModel):
    """Partial update payload for a worker profile."""

    name: str | None = Field(default=None, min_length=2, max_length=120)
    locality_id: int | None = None
    experience_years: float | None = Field(default=None, ge=0.0, le=60.0)
    expected_daily_wage: int | None = Field(default=None, ge=100, le=10000)
    wage_negotiable: bool | None = None
    travel_radius_km: float | None = Field(default=None, ge=1.0, le=100.0)
    availability_status: AvailabilityStatus | None = None
    shift_preference: ShiftType | None = None
    available_weekdays: list[WeekdayType] | None = None
    bio_note: str | None = Field(default=None, max_length=255)
    skills: list[WorkerSkillInput] | None = None


class WorkerOut(BaseModel):
    """Serialized worker profile with masked phone unless explicitly permitted."""

    worker_id: int
    user_id: int
    name: str
    masked_phone: str
    phone: str | None = None
    locality: LocalityOut
    preferred_language: str
    is_verified: bool
    experience_years: float
    expected_daily_wage: int
    wage_negotiable: bool
    travel_radius_km: float
    availability_status: AvailabilityStatus
    shift_preference: ShiftType
    available_weekdays: list[str]
    completed_jobs_count: int
    avg_rating: float | None
    bio_note: str | None
    skills: list[WorkerSkillOut]


class EmployerCreate(BaseModel):
    """Registration payload for creating a new local employer."""

    name: str = Field(min_length=2, max_length=120)
    phone: str = Field(min_length=6, max_length=30)
    locality_id: int
    preferred_language: str = Field(default="en", max_length=16)
    employer_type: EmployerType = "household"
    organization_name: str | None = Field(default=None, max_length=140)


class EmployerOut(BaseModel):
    """Serialized employer profile."""

    employer_id: int
    user_id: int
    name: str
    masked_phone: str
    phone: str | None = None
    locality: LocalityOut
    preferred_language: str
    is_verified: bool
    employer_type: EmployerType
    organization_name: str | None
    avg_rating: float | None
    total_jobs_posted: int


class JobSkillInput(BaseModel):
    """Skill requirement attached when creating a job."""

    skill_id: int
    is_mandatory: bool = True


class JobSkillOut(BaseModel):
    """Serialized skill requirement on a job."""

    skill_id: int
    slug: str
    name: str
    short_label: str
    icon_key: str
    is_mandatory: bool


class JobCreate(BaseModel):
    """Payload to post a new daily-wage job."""

    employer_id: int
    title: str = Field(min_length=3, max_length=160)
    sector: str = Field(min_length=2, max_length=64)
    description: str | None = Field(default=None, max_length=500)
    daily_wage: int = Field(ge=100, le=10000)
    wage_negotiable: bool = False
    work_date: date
    duration_days: int = Field(default=1, ge=1, le=30)
    shift: ShiftType = "full_day"
    start_time: str = Field(default="08:00", max_length=10)
    hours_per_day: float = Field(default=8.0, ge=1.0, le=16.0)
    workers_needed: int = Field(default=1, ge=1, le=50)
    locality_id: int
    skills: list[JobSkillInput] = Field(min_length=1)


class JobStatusUpdate(BaseModel):
    """Update job lifecycle status."""

    status: JobStatus


class JobOut(BaseModel):
    """Serialized job listing with employer summary and required skills."""

    id: int
    employer_id: int
    employer_user_id: int
    employer_name: str
    employer_org: str | None
    employer_type: str
    employer_verified: bool
    employer_rating: float | None
    title: str
    sector: str
    description: str | None
    daily_wage: int
    wage_negotiable: bool
    work_date: date
    duration_days: int
    shift: ShiftType
    start_time: str
    hours_per_day: float
    workers_needed: int
    locality: LocalityOut
    status: JobStatus
    required_skills: list[JobSkillOut]
    engagement_count: int = 0
    created_at: datetime


class ScoreBreakdown(BaseModel):
    """Normalized factor scores (0.0 to 1.0) feeding the weighted formula."""

    skill: float
    location: float
    availability: float
    experience: float
    wage: float


class MatchExplanationOut(BaseModel):
    """Transparent match score breakdown and human-readable reasons."""

    total_score: float
    distance_km: float
    eligible: bool
    exclusion_reasons: list[str]
    breakdown: ScoreBreakdown
    reasons: list[str]


class RankedWorkerMatchOut(BaseModel):
    """Worker recommendation for a specific job."""

    worker: WorkerOut
    match: MatchExplanationOut
    existing_engagement_id: int | None = None
    existing_engagement_status: str | None = None


class RankedJobMatchOut(BaseModel):
    """Job recommendation for a specific worker."""

    job: JobOut
    match: MatchExplanationOut
    existing_engagement_id: int | None = None
    existing_engagement_status: str | None = None


class JobRecommendationsResponse(BaseModel):
    """Ranked eligible workers plus optional excluded diagnostics for a job."""

    job: JobOut
    eligible_matches: list[RankedWorkerMatchOut]
    excluded_candidates: list[RankedWorkerMatchOut]


class WorkerRecommendationsResponse(BaseModel):
    """Ranked eligible jobs plus excluded diagnostics for a worker."""

    worker: WorkerOut
    eligible_matches: list[RankedJobMatchOut]
    excluded_jobs: list[RankedJobMatchOut]


class EngagementCreate(BaseModel):
    """Worker application or employer invitation payload."""

    job_id: int
    worker_id: int
    initiated_by: InitiatedByType
    proposed_wage: int | None = Field(default=None, ge=100, le=10000)
    message: str | None = Field(default=None, max_length=255)


class EngagementRespond(BaseModel):
    """Accept, decline, withdraw, or complete an engagement (with optional rating)."""

    status: EngagementStatus
    proposed_wage: int | None = Field(default=None, ge=100, le=10000)
    worker_rating: int | None = Field(default=None, ge=1, le=5)
    employer_rating: int | None = Field(default=None, ge=1, le=5)


class EngagementOut(BaseModel):
    """Serialized application/invitation with consent-gated phone visibility."""

    id: int
    job_id: int
    job_title: str
    job_status: str
    job_work_date: date
    job_daily_wage: int
    job_locality_name: str
    employer_id: int
    employer_user_id: int
    employer_name: str
    employer_org: str | None
    employer_contact_phone: str | None = None
    worker_id: int
    worker_user_id: int
    worker_name: str
    worker_locality_name: str
    worker_contact_phone: str | None = None
    initiated_by: InitiatedByType
    status: EngagementStatus
    proposed_wage: int | None
    match_score: float | None
    match_explanation: MatchExplanationOut | None = None
    contact_shared: bool
    message: str | None
    worker_rating: int | None
    employer_rating: int | None
    created_at: datetime
    updated_at: datetime


class NotificationOut(BaseModel):
    """Serialized in-app notification."""

    id: int
    user_id: int
    type: str
    title: str
    message: str
    related_job_id: int | None
    related_engagement_id: int | None
    is_read: bool
    created_at: datetime


class ReportCreate(BaseModel):
    """Safety or wage dispute report submission."""

    reporter_user_id: int
    target_type: Literal["job", "user"]
    target_id: int
    reason: str = Field(min_length=3, max_length=120)
    details: str | None = Field(default=None, max_length=400)


class ReportOut(BaseModel):
    """Serialized safety report."""

    id: int
    reporter_user_id: int
    target_type: str
    target_id: int
    reason: str
    details: str | None
    status: str
    created_at: datetime


class DemoProfileSummary(BaseModel):
    """Quick demo switcher profile entry."""

    user_id: int
    profile_id: int
    role: RoleType
    name: str
    subtitle: str
    locality_name: str


class DemoProfilesResponse(BaseModel):
    """Grouped demo profiles for one-click role switching."""

    workers: list[DemoProfileSummary]
    employers: list[DemoProfileSummary]


class EvaluationCandidateSummary(BaseModel):
    """Compact candidate summary used in evaluation comparison output."""

    worker_name: str
    distance_km: float
    score: float | None = None
    reasons: list[str] = Field(default_factory=list)


class EvaluationCaseResult(BaseModel):
    """Baseline vs. weighted engine comparison on one curated scenario."""

    name: str
    job_title: str
    expected_top_worker: str
    baseline_top_worker: str | None
    engine_top_worker: str | None
    baseline_top1_hit: bool
    engine_top1_hit: bool
    baseline_precision_at_3: float
    engine_precision_at_3: float
    expected_exclusions_verified: bool
    baseline_top_3: list[EvaluationCandidateSummary]
    engine_top_3: list[EvaluationCandidateSummary]
    notes: str


class EvaluationReportResponse(BaseModel):
    """Aggregate evaluation metrics comparing weighted engine against baseline."""

    total_cases: int
    baseline_top1_accuracy: float
    engine_top1_accuracy: float
    baseline_mean_precision_at_3: float
    engine_mean_precision_at_3: float
    exclusion_check_rate: float
    cases: list[EvaluationCaseResult]
