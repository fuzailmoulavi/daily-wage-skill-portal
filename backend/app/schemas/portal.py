"""Pydantic v2 schemas for 4-role auth, profiles, jobs, projects, personalization, and intelligence."""

from datetime import date, datetime
from typing import Any, Literal

from pydantic import BaseModel, Field, model_validator


RoleType = Literal["worker", "employer", "client", "professional"]
AvailabilityStatus = Literal["available", "busy", "on_leave"]
ShiftType = Literal["morning", "afternoon", "full_day", "flexible"]
EmployerType = Literal["household", "contractor", "business", "farm"]
ClientType = Literal["homeowner", "developer", "business", "institution"]
JobStatus = Literal["open", "filled", "in_progress", "completed", "cancelled"]
ProjectStatus = Literal["open", "active", "completed", "cancelled"]
EngagementStatus = Literal["pending", "accepted", "declined", "withdrawn", "completed"]
InitiatedByType = Literal["worker", "employer", "client", "professional"]
MatchingContextType = Literal["daily_wage", "professional_project"]
FeeUnitType = Literal["per_project", "daily", "per_sqft"]
WeekdayType = Literal["mon", "tue", "wed", "thu", "fri", "sat", "sun"]


class LocalityOut(BaseModel):
    """Approximate city locality or junction."""

    id: int
    name: str
    zone: str
    latitude: float
    longitude: float


class SkillOut(BaseModel):
    """Shared daily-wage skill taxonomy item."""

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
    """Daily-wage sector metadata."""

    slug: str
    name: str
    icon_key: str
    description: str


class SpecializationOut(BaseModel):
    """Professional specialization taxonomy item."""

    slug: str
    name: str
    icon_key: str
    description: str
    related_slugs: list[str]


class TaxonomyOut(BaseModel):
    """Combined daily-wage and professional reference catalogs."""

    sectors: list[SectorOut]
    skills: list[SkillOut]
    professional_specializations: list[SpecializationOut] = Field(default_factory=list)
    standard_qualifications: list[str] = Field(default_factory=list)
    standard_licenses: list[str] = Field(default_factory=list)


class AccountSummaryOut(BaseModel):
    """Authenticated role-specific account summary."""

    account_id: int
    user_id: int
    role: RoleType
    login_identifier: str
    full_name: str
    masked_phone: str
    phone: str | None = None
    locality: LocalityOut
    is_verified: bool
    profile_id: int


class AuthLoginRequest(BaseModel):
    """Login request using role-specific identifier and password/PIN."""

    login_identifier: str = Field(min_length=3, max_length=80)
    password: str = Field(min_length=4, max_length=100)


class AuthDemoLoginRequest(BaseModel):
    """One-click demo account login issuing a genuine signed JWT."""

    account_id: int


class AuthRegisterRequest(BaseModel):
    """Role-specific registration supporting separate accounts per role."""

    role: RoleType
    login_identifier: str = Field(min_length=3, max_length=80)
    password: str = Field(min_length=4, max_length=100)
    full_name: str = Field(min_length=2, max_length=120)
    phone: str = Field(min_length=6, max_length=30)
    locality_id: int
    preferred_language: str = Field(default="en", max_length=16)

    # Worker optional fields
    experience_years: float = Field(default=1.0, ge=0.0, le=60.0)
    expected_daily_wage: int = Field(default=700, ge=100, le=20000)
    wage_negotiable: bool = True
    travel_radius_km: float = Field(default=10.0, ge=1.0, le=100.0)
    shift_preference: ShiftType = "full_day"
    available_weekdays: list[WeekdayType] = Field(
        default_factory=lambda: ["mon", "tue", "wed", "thu", "fri", "sat"]
    )
    skill_ids: list[int] = Field(default_factory=list)
    bio_note: str | None = Field(default=None, max_length=300)

    # Employer / Client fields
    organization_name: str | None = Field(default=None, max_length=140)
    employer_type: EmployerType = "household"
    client_type: ClientType = "homeowner"

    # Professional fields
    specialization: str = Field(default="civil_engineer", max_length=64)
    secondary_specializations: list[str] = Field(default_factory=list)
    qualifications: list[str] = Field(default_factory=list)
    licenses: list[str] = Field(default_factory=list)
    expected_fee: int = Field(default=50000, ge=500, le=10000000)
    fee_unit: FeeUnitType = "per_project"


class AuthTokenResponse(BaseModel):
    """JWT access token and active account metadata."""

    access_token: str
    token_type: str = "bearer"
    account: AccountSummaryOut


class DocumentCreate(BaseModel):
    """Submit a verification document or professional license."""

    doc_type: str = Field(min_length=2, max_length=60)
    title: str = Field(min_length=2, max_length=140)
    reference_number: str = Field(min_length=2, max_length=80)


class DocumentOut(BaseModel):
    """Serialized verification document."""

    id: int
    account_id: int
    doc_type: str
    title: str
    reference_number: str
    verified_status: str
    created_at: datetime


class WorkerSkillInput(BaseModel):
    """Skill assignment for a worker profile."""

    skill_id: int
    is_primary: bool = False
    years_in_skill: float = Field(default=1.0, ge=0.0, le=60.0)


class WorkerSkillOut(BaseModel):
    """Serialized worker skill."""

    skill_id: int
    slug: str
    name: str
    short_label: str
    sector: str
    icon_key: str
    is_primary: bool
    years_in_skill: float


class WorkerUpdate(BaseModel):
    """Partial update payload for a worker profile."""

    full_name: str | None = Field(default=None, min_length=2, max_length=120)
    locality_id: int | None = None
    experience_years: float | None = Field(default=None, ge=0.0, le=60.0)
    expected_daily_wage: int | None = Field(default=None, ge=100, le=20000)
    wage_negotiable: bool | None = None
    travel_radius_km: float | None = Field(default=None, ge=1.0, le=100.0)
    availability_status: AvailabilityStatus | None = None
    shift_preference: ShiftType | None = None
    available_weekdays: list[WeekdayType] | None = None
    bio_note: str | None = Field(default=None, max_length=255)
    skills: list[WorkerSkillInput] | None = None


class WorkerOut(BaseModel):
    """Serialized worker profile with privacy-gated phone visibility."""

    worker_id: int
    account_id: int
    user_id: int
    name: str
    masked_phone: str
    phone: str | None = None
    locality: LocalityOut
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


class EmployerOut(BaseModel):
    """Serialized employer profile."""

    employer_id: int
    account_id: int
    user_id: int
    name: str
    masked_phone: str
    phone: str | None = None
    locality: LocalityOut
    is_verified: bool
    employer_type: EmployerType
    organization_name: str | None
    avg_rating: float | None
    total_jobs_posted: int


class ClientOut(BaseModel):
    """Serialized client / project owner profile."""

    client_id: int
    account_id: int
    user_id: int
    name: str
    masked_phone: str
    phone: str | None = None
    locality: LocalityOut
    is_verified: bool
    client_type: ClientType
    organization_name: str | None
    avg_rating: float | None
    total_projects_posted: int


class PortfolioItemCreate(BaseModel):
    """Create a completed project showcase item."""

    title: str = Field(min_length=3, max_length=160)
    category: str = Field(min_length=2, max_length=64)
    location_name: str = Field(min_length=2, max_length=120)
    completion_year: int = Field(ge=1980, le=2035)
    project_value_inr: int | None = Field(default=None, ge=0)
    summary: str = Field(min_length=5, max_length=400)


class PortfolioItemOut(BaseModel):
    """Serialized portfolio item."""

    id: int
    professional_id: int
    title: str
    category: str
    location_name: str
    completion_year: int
    project_value_inr: int | None
    summary: str


class ProfessionalUpdate(BaseModel):
    """Partial update for a professional's credentials, fee, and availability."""

    full_name: str | None = Field(default=None, min_length=2, max_length=120)
    locality_id: int | None = None
    specialization: str | None = None
    secondary_specializations: list[str] | None = None
    qualifications: list[str] | None = None
    licenses: list[str] | None = None
    experience_years: float | None = Field(default=None, ge=0.0, le=60.0)
    expected_fee: int | None = Field(default=None, ge=500, le=10000000)
    fee_unit: FeeUnitType | None = None
    travel_radius_km: float | None = Field(default=None, ge=1.0, le=200.0)
    availability_status: AvailabilityStatus | None = None
    bio_note: str | None = Field(default=None, max_length=300)


class ProfessionalOut(BaseModel):
    """Serialized professional profile with qualifications, licenses, and portfolio."""

    professional_id: int
    account_id: int
    user_id: int
    name: str
    masked_phone: str
    phone: str | None = None
    locality: LocalityOut
    is_verified: bool
    specialization: str
    secondary_specializations: list[str]
    qualifications: list[str]
    licenses: list[str]
    experience_years: float
    expected_fee: int
    fee_unit: FeeUnitType
    travel_radius_km: float
    availability_status: AvailabilityStatus
    completed_projects_count: int
    avg_rating: float | None
    bio_note: str | None
    portfolio_items: list[PortfolioItemOut] = Field(default_factory=list)


class JobSkillInput(BaseModel):
    """Skill requirement attached to a daily-wage job."""

    skill_id: int
    is_mandatory: bool = True


class JobSkillOut(BaseModel):
    """Serialized job skill."""

    skill_id: int
    slug: str
    name: str
    short_label: str
    icon_key: str
    is_mandatory: bool


class JobCreate(BaseModel):
    """Payload for an Employer to post a daily-wage job."""

    title: str = Field(min_length=3, max_length=160)
    sector: str = Field(min_length=2, max_length=64)
    description: str | None = Field(default=None, max_length=500)
    daily_wage: int = Field(ge=100, le=20000)
    wage_negotiable: bool = False
    work_date: date
    duration_days: int = Field(default=1, ge=1, le=30)
    shift: ShiftType = "full_day"
    start_time: str = Field(default="08:00", max_length=10)
    hours_per_day: float = Field(default=8.0, ge=1.0, le=16.0)
    workers_needed: int = Field(default=1, ge=1, le=50)
    locality_id: int
    skills: list[JobSkillInput] = Field(min_length=1)


class JobOut(BaseModel):
    """Serialized daily-wage job listing."""

    id: int
    employer_id: int
    employer_account_id: int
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


class ProjectCreate(BaseModel):
    """Payload for a Client to post a professional project."""

    title: str = Field(min_length=3, max_length=180)
    specialization: str = Field(min_length=2, max_length=64)
    scope_summary: str = Field(min_length=5, max_length=600)
    budget_min: int = Field(ge=1000, le=100000000)
    budget_max: int = Field(ge=1000, le=100000000)
    start_date: date
    duration_weeks: int = Field(default=4, ge=1, le=156)
    locality_id: int
    required_qualifications: list[str] = Field(default_factory=list)
    required_licenses: list[str] = Field(default_factory=list)
    preferred_specializations: list[str] = Field(default_factory=list)


class ProjectOut(BaseModel):
    """Serialized professional project."""

    id: int
    client_id: int
    client_account_id: int
    client_name: str
    client_org: str | None
    client_type: str
    client_verified: bool
    client_rating: float | None
    title: str
    specialization: str
    scope_summary: str
    budget_min: int
    budget_max: int
    start_date: date
    duration_weeks: int
    locality: LocalityOut
    required_qualifications: list[str]
    required_licenses: list[str]
    preferred_specializations: list[str]
    status: ProjectStatus
    engagement_count: int = 0
    created_at: datetime


class StatusUpdate(BaseModel):
    """Generic lifecycle status update."""

    status: str


class MatchExplanationOut(BaseModel):
    """Transparent match score breakdown and human-readable reasons."""

    total_score: float
    distance_km: float
    eligible: bool
    exclusion_reasons: list[str]
    breakdown: dict[str, float]
    weights_used: dict[str, float]
    reasons: list[str]


class RankedWorkerMatchOut(BaseModel):
    """Worker recommendation for a daily job."""

    worker: WorkerOut
    match: MatchExplanationOut
    existing_engagement_id: int | None = None
    existing_engagement_status: str | None = None


class RankedJobMatchOut(BaseModel):
    """Daily job recommendation for a worker."""

    job: JobOut
    match: MatchExplanationOut
    existing_engagement_id: int | None = None
    existing_engagement_status: str | None = None


class RankedProfessionalMatchOut(BaseModel):
    """Professional recommendation for a project."""

    professional: ProfessionalOut
    match: MatchExplanationOut
    existing_engagement_id: int | None = None
    existing_engagement_status: str | None = None


class RankedProjectMatchOut(BaseModel):
    """Project recommendation for a professional."""

    project: ProjectOut
    match: MatchExplanationOut
    existing_engagement_id: int | None = None
    existing_engagement_status: str | None = None


class JobRecommendationsResponse(BaseModel):
    """Ranked eligible workers and excluded diagnostics for a daily job."""

    job: JobOut
    weights_used: dict[str, float]
    eligible_matches: list[RankedWorkerMatchOut]
    excluded_candidates: list[RankedWorkerMatchOut]


class WorkerRecommendationsResponse(BaseModel):
    """Ranked eligible jobs and excluded diagnostics for a worker."""

    worker: WorkerOut
    weights_used: dict[str, float]
    eligible_matches: list[RankedJobMatchOut]
    excluded_jobs: list[RankedJobMatchOut]


class ProjectRecommendationsResponse(BaseModel):
    """Ranked eligible professionals and excluded diagnostics for a project."""

    project: ProjectOut
    weights_used: dict[str, float]
    eligible_matches: list[RankedProfessionalMatchOut]
    excluded_candidates: list[RankedProfessionalMatchOut]


class ProfessionalRecommendationsResponse(BaseModel):
    """Ranked eligible projects and excluded diagnostics for a professional."""

    professional: ProfessionalOut
    weights_used: dict[str, float]
    eligible_matches: list[RankedProjectMatchOut]
    excluded_projects: list[RankedProjectMatchOut]


class EngagementCreate(BaseModel):
    """Apply or invite payload for either a daily job or a professional project."""

    opportunity_type: Literal["job", "project"] = "job"
    job_id: int | None = None
    project_id: int | None = None
    worker_id: int | None = None
    professional_id: int | None = None
    proposed_amount: int | None = Field(default=None, ge=100, le=100000000)
    message: str | None = Field(default=None, max_length=300)


class EngagementRespond(BaseModel):
    """Accept, decline, withdraw, or complete an engagement (with optional review)."""

    status: EngagementStatus
    proposed_amount: int | None = Field(default=None, ge=100, le=100000000)
    rating: int | None = Field(default=None, ge=1, le=5)
    review_comment: str | None = Field(default=None, max_length=300)


class EngagementOut(BaseModel):
    """Serialized job or project engagement with consent-gated phone visibility."""

    id: int
    opportunity_type: Literal["job", "project"]
    opportunity_id: int
    opportunity_title: str
    opportunity_status: str
    opportunity_date: date
    opportunity_budget_label: str
    locality_name: str
    owner_account_id: int
    owner_name: str
    owner_org: str | None
    owner_contact_phone: str | None = None
    candidate_account_id: int
    candidate_name: str
    candidate_locality_name: str
    candidate_contact_phone: str | None = None
    initiated_by: InitiatedByType
    status: EngagementStatus
    proposed_amount: int | None
    match_score: float | None
    match_explanation: MatchExplanationOut | None = None
    contact_shared: bool
    message: str | None
    my_review_submitted: bool = False
    created_at: datetime
    updated_at: datetime


class MatchingPreferenceUpdate(BaseModel):
    """Save normalized personalized matching weights and independent hard filters."""

    weights: dict[str, float]
    hard_filters: dict[str, Any] = Field(default_factory=dict)

    @model_validator(mode="after")
    def validate_weights_sum(self) -> "MatchingPreferenceUpdate":
        if not self.weights:
            raise ValueError("Weights dictionary cannot be empty")
        if any(v < 0.0 for v in self.weights.values()):
            raise ValueError("All weights must be non-negative")
        total = sum(self.weights.values())
        if abs(total - 1.0) > 0.02 and abs(total - 100.0) > 1.0:
            raise ValueError("Weights must sum to 1.0 (or 100%)")
        return self


class MatchingPreferenceOut(BaseModel):
    """Account-scoped personalized matching configuration."""

    context: MatchingContextType
    is_custom: bool
    weights: dict[str, float]
    default_weights: dict[str, float]
    hard_filters: dict[str, Any]


class InteractionCreate(BaseModel):
    """Record user view/click/apply/outcome signal for intelligence pipeline."""

    context: MatchingContextType
    entity_type: Literal["job", "project", "worker", "professional"]
    entity_id: int
    action: Literal["view", "click", "apply", "invite", "accept", "complete"]


class InteractionSummaryOut(BaseModel):
    """Aggregated marketplace interaction signals and cold-start readiness status."""

    total_interactions: int
    counts_by_action: dict[str, int]
    ml_ready_threshold: int
    ml_active: bool
    strategy_note: str


class ForecastPointOut(BaseModel):
    """Single historical or predicted weekly point with uncertainty interval."""

    week_start: date
    actual: int | None = None
    moving_avg: float | None = None
    exp_smoothing: float | None = None
    lower_bound: float | None = None
    upper_bound: float | None = None
    is_forecast: bool


class DemandForecastSeriesOut(BaseModel):
    """Forecast series for one occupation and locality within daily_wage or project track."""

    series_type: Literal["daily_wage", "professional_project"]
    occupation_key: str
    occupation_label: str
    locality_name: str
    trend: Literal["rising", "stable", "cooling"]
    latest_weekly_postings: int
    next_week_estimate: float
    uncertainty_range: str
    backtest_mae: float
    points: list[ForecastPointOut]


class DemandForecastResponse(BaseModel):
    """Separate demand forecasting series for daily-wage and professional-project markets."""

    daily_wage_series: list[DemandForecastSeriesOut]
    professional_series: list[DemandForecastSeriesOut]
    disclaimer: str


class NotificationOut(BaseModel):
    """Serialized in-app notification."""

    id: int
    account_id: int
    type: str
    title: str
    message: str
    related_entity_type: str | None
    related_entity_id: int | None
    related_engagement_id: int | None
    is_read: bool
    created_at: datetime


class ReportCreate(BaseModel):
    """Safety or dispute report submission."""

    target_type: Literal["job", "project", "account"]
    target_id: int
    reason: str = Field(min_length=3, max_length=120)
    details: str | None = Field(default=None, max_length=400)


class ReportOut(BaseModel):
    """Serialized safety report."""

    id: int
    reporter_account_id: int
    target_type: str
    target_id: int
    reason: str
    details: str | None
    status: str
    created_at: datetime


class DemoAccountSummary(BaseModel):
    """One-click demo account entry grouped by role."""

    account_id: int
    user_id: int
    profile_id: int
    role: RoleType
    login_identifier: str
    name: str
    subtitle: str
    locality_name: str


class DemoProfilesResponse(BaseModel):
    """Grouped demo profiles across all 4 marketplace roles."""

    workers: list[DemoAccountSummary]
    employers: list[DemoAccountSummary]
    clients: list[DemoAccountSummary]
    professionals: list[DemoAccountSummary]


class EvaluationCandidateSummary(BaseModel):
    """Compact candidate summary used in evaluation comparison."""

    candidate_name: str
    distance_km: float
    score: float | None = None
    reasons: list[str] = Field(default_factory=list)


class EvaluationCaseResult(BaseModel):
    """Baseline vs. weighted engine comparison on one scenario with P@3 and NDCG@3."""

    context: MatchingContextType
    name: str
    opportunity_title: str
    expected_top_candidate: str
    baseline_top_candidate: str | None
    engine_top_candidate: str | None
    baseline_top1_hit: bool
    engine_top1_hit: bool
    baseline_precision_at_3: float
    engine_precision_at_3: float
    baseline_ndcg_at_3: float
    engine_ndcg_at_3: float
    expected_exclusions_verified: bool
    baseline_top_3: list[EvaluationCandidateSummary]
    engine_top_3: list[EvaluationCandidateSummary]
    notes: str


class EvaluationReportResponse(BaseModel):
    """Combined evaluation metrics for both Daily-Wage and Professional matching engines."""

    total_cases: int
    baseline_top1_accuracy: float
    engine_top1_accuracy: float
    baseline_mean_precision_at_3: float
    engine_mean_precision_at_3: float
    baseline_mean_ndcg_at_3: float
    engine_mean_ndcg_at_3: float
    exclusion_check_rate: float
    cases: list[EvaluationCaseResult]
