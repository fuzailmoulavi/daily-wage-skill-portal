export type RoleType = "worker" | "employer" | "client" | "professional";
export type MatchingContextType = "daily_wage" | "professional_project";

export interface Locality {
  id: number;
  name: string;
  zone: string;
  latitude: number;
  longitude: number;
}

export interface Skill {
  id: number;
  slug: string;
  name: string;
  short_label: string;
  sector: string;
  icon_key: string;
  description: string;
  typical_wage_min: number;
  typical_wage_max: number;
  related_slugs: string[];
}

export interface Sector {
  slug: string;
  name: string;
  icon_key: string;
  description: string;
}

export interface Specialization {
  slug: string;
  name: string;
  icon_key: string;
  description: string;
  related_slugs: string[];
}

export interface Taxonomy {
  sectors: Sector[];
  skills: Skill[];
  professional_specializations: Specialization[];
  standard_qualifications: string[];
  standard_licenses: string[];
}

export interface AccountSummary {
  account_id: number;
  user_id: number;
  role: RoleType;
  login_identifier: string;
  full_name: string;
  masked_phone: string;
  phone: string | null;
  locality: Locality;
  is_verified: boolean;
  profile_id: number;
}

export interface AuthTokenResponse {
  access_token: string;
  token_type: string;
  account: AccountSummary;
}

export interface UserDocument {
  id: number;
  account_id: number;
  doc_type: string;
  title: string;
  reference_number: string;
  verified_status: string;
  created_at: string;
}

export interface WorkerSkill {
  skill_id: number;
  slug: string;
  name: string;
  short_label: string;
  sector: string;
  icon_key: string;
  is_primary: boolean;
  years_in_skill: number;
}

export interface WorkerProfile {
  worker_id: number;
  account_id: number;
  user_id: number;
  name: string;
  masked_phone: string;
  phone: string | null;
  locality: Locality;
  is_verified: boolean;
  experience_years: number;
  expected_daily_wage: number;
  wage_negotiable: boolean;
  travel_radius_km: number;
  availability_status: "available" | "busy" | "on_leave";
  shift_preference: "morning" | "afternoon" | "full_day" | "flexible";
  available_weekdays: string[];
  completed_jobs_count: number;
  avg_rating: number | null;
  bio_note: string | null;
  skills: WorkerSkill[];
}

export interface EmployerProfile {
  employer_id: number;
  account_id: number;
  user_id: number;
  name: string;
  masked_phone: string;
  phone: string | null;
  locality: Locality;
  is_verified: boolean;
  employer_type: "household" | "contractor" | "business" | "farm";
  organization_name: string | null;
  avg_rating: number | null;
  total_jobs_posted: number;
}

export interface ClientProfile {
  client_id: number;
  account_id: number;
  user_id: number;
  name: string;
  masked_phone: string;
  phone: string | null;
  locality: Locality;
  is_verified: boolean;
  client_type: "homeowner" | "developer" | "business" | "institution";
  organization_name: string | null;
  avg_rating: number | null;
  total_projects_posted: number;
}

export interface PortfolioItem {
  id: number;
  professional_id: number;
  title: string;
  category: string;
  location_name: string;
  completion_year: number;
  project_value_inr: number | null;
  summary: string;
}

export interface ProfessionalProfile {
  professional_id: number;
  account_id: number;
  user_id: number;
  name: string;
  masked_phone: string;
  phone: string | null;
  locality: Locality;
  is_verified: boolean;
  specialization: string;
  secondary_specializations: string[];
  qualifications: string[];
  licenses: string[];
  experience_years: number;
  expected_fee: number;
  fee_unit: "per_project" | "daily" | "per_sqft";
  travel_radius_km: number;
  availability_status: "available" | "busy" | "on_leave";
  completed_projects_count: number;
  avg_rating: number | null;
  bio_note: string | null;
  portfolio_items: PortfolioItem[];
}

export interface JobSkill {
  skill_id: number;
  slug: string;
  name: string;
  short_label: string;
  icon_key: string;
  is_mandatory: boolean;
}

export interface Job {
  id: number;
  employer_id: number;
  employer_account_id: number;
  employer_name: string;
  employer_org: string | null;
  employer_type: string;
  employer_verified: boolean;
  employer_rating: number | null;
  title: string;
  sector: string;
  description: string | null;
  daily_wage: number;
  wage_negotiable: boolean;
  work_date: string;
  duration_days: number;
  shift: "morning" | "afternoon" | "full_day" | "flexible";
  start_time: string;
  hours_per_day: number;
  workers_needed: number;
  locality: Locality;
  status: "open" | "filled" | "in_progress" | "completed" | "cancelled";
  required_skills: JobSkill[];
  engagement_count: number;
  created_at: string;
}

export interface Project {
  id: number;
  client_id: number;
  client_account_id: number;
  client_name: string;
  client_org: string | null;
  client_type: string;
  client_verified: boolean;
  client_rating: number | null;
  title: string;
  specialization: string;
  scope_summary: string;
  budget_min: number;
  budget_max: number;
  start_date: string;
  duration_weeks: number;
  locality: Locality;
  required_qualifications: string[];
  required_licenses: string[];
  preferred_specializations: string[];
  status: "open" | "active" | "completed" | "cancelled";
  engagement_count: number;
  created_at: string;
}

export interface MatchExplanation {
  total_score: number;
  distance_km: number;
  eligible: boolean;
  exclusion_reasons: string[];
  breakdown: Record<string, number>;
  weights_used: Record<string, number>;
  reasons: string[];
}

export interface RankedWorkerMatch {
  worker: WorkerProfile;
  match: MatchExplanation;
  existing_engagement_id: number | null;
  existing_engagement_status: string | null;
}

export interface RankedJobMatch {
  job: Job;
  match: MatchExplanation;
  existing_engagement_id: number | null;
  existing_engagement_status: string | null;
}

export interface RankedProfessionalMatch {
  professional: ProfessionalProfile;
  match: MatchExplanation;
  existing_engagement_id: number | null;
  existing_engagement_status: string | null;
}

export interface RankedProjectMatch {
  project: Project;
  match: MatchExplanation;
  existing_engagement_id: number | null;
  existing_engagement_status: string | null;
}

export interface JobRecommendationsResponse {
  job: Job;
  weights_used: Record<string, number>;
  eligible_matches: RankedWorkerMatch[];
  excluded_candidates: RankedWorkerMatch[];
}

export interface WorkerRecommendationsResponse {
  worker: WorkerProfile;
  weights_used: Record<string, number>;
  eligible_matches: RankedJobMatch[];
  excluded_jobs: RankedJobMatch[];
}

export interface ProjectRecommendationsResponse {
  project: Project;
  weights_used: Record<string, number>;
  eligible_matches: RankedProfessionalMatch[];
  excluded_candidates: RankedProfessionalMatch[];
}

export interface ProfessionalRecommendationsResponse {
  professional: ProfessionalProfile;
  weights_used: Record<string, number>;
  eligible_matches: RankedProjectMatch[];
  excluded_projects: RankedProjectMatch[];
}

export interface Engagement {
  id: number;
  opportunity_type: "job" | "project";
  opportunity_id: number;
  opportunity_title: string;
  opportunity_status: string;
  opportunity_date: string;
  opportunity_budget_label: string;
  locality_name: string;
  owner_account_id: number;
  owner_name: string;
  owner_org: string | null;
  owner_contact_phone: string | null;
  candidate_account_id: number;
  candidate_name: string;
  candidate_locality_name: string;
  candidate_contact_phone: string | null;
  initiated_by: RoleType;
  status: "pending" | "accepted" | "declined" | "withdrawn" | "completed";
  proposed_amount: number | null;
  match_score: number | null;
  match_explanation: MatchExplanation | null;
  contact_shared: boolean;
  message: string | null;
  my_review_submitted: boolean;
  created_at: string;
  updated_at: string;
}

export interface MatchingPreference {
  context: MatchingContextType;
  is_custom: boolean;
  weights: Record<string, number>;
  default_weights: Record<string, number>;
  hard_filters: Record<string, unknown>;
}

export interface NotificationItem {
  id: number;
  account_id: number;
  type: string;
  title: string;
  message: string;
  related_entity_type: string | null;
  related_entity_id: number | null;
  related_engagement_id: number | null;
  is_read: boolean;
  created_at: string;
}

export interface DemoAccountSummary {
  account_id: number;
  user_id: number;
  profile_id: number;
  role: RoleType;
  login_identifier: string;
  name: string;
  subtitle: string;
  locality_name: string;
}

export interface DemoProfiles {
  workers: DemoAccountSummary[];
  employers: DemoAccountSummary[];
  clients: DemoAccountSummary[];
  professionals: DemoAccountSummary[];
}

export interface EvaluationCandidateSummary {
  candidate_name: string;
  distance_km: number;
  score: number | null;
  reasons: string[];
}

export interface EvaluationCaseResult {
  context: MatchingContextType;
  name: string;
  opportunity_title: string;
  expected_top_candidate: string;
  baseline_top_candidate: string | null;
  engine_top_candidate: string | null;
  baseline_top1_hit: boolean;
  engine_top1_hit: boolean;
  baseline_precision_at_3: number;
  engine_precision_at_3: number;
  baseline_ndcg_at_3: number;
  engine_ndcg_at_3: number;
  expected_exclusions_verified: boolean;
  baseline_top_3: EvaluationCandidateSummary[];
  engine_top_3: EvaluationCandidateSummary[];
  notes: string;
}

export interface EvaluationReport {
  total_cases: number;
  baseline_top1_accuracy: number;
  engine_top1_accuracy: number;
  baseline_mean_precision_at_3: number;
  engine_mean_precision_at_3: number;
  baseline_mean_ndcg_at_3: number;
  engine_mean_ndcg_at_3: number;
  exclusion_check_rate: number;
  cases: EvaluationCaseResult[];
}

export interface InteractionSummary {
  total_interactions: number;
  counts_by_action: Record<string, number>;
  ml_ready_threshold: number;
  ml_active: boolean;
  strategy_note: string;
}

export interface ForecastPoint {
  week_start: string;
  actual: number | null;
  moving_avg: number | null;
  exp_smoothing: number | null;
  lower_bound: number | null;
  upper_bound: number | null;
  is_forecast: boolean;
}

export interface DemandForecastSeries {
  series_type: "daily_wage" | "professional_project";
  occupation_key: string;
  occupation_label: string;
  locality_name: string;
  trend: "rising" | "stable" | "cooling";
  latest_weekly_postings: number;
  next_week_estimate: number;
  uncertainty_range: string;
  backtest_mae: number;
  points: ForecastPoint[];
}

export interface DemandForecastResponse {
  daily_wage_series: DemandForecastSeries[];
  professional_series: DemandForecastSeries[];
  disclaimer: string;
}

export interface QueuedAction {
  id: string;
  account_id: number;
  label: string;
  endpoint: string;
  method: "POST" | "PATCH";
  body: Record<string, unknown>;
  created_at: string;
  status: "pending_sync";
}
