"""Dual explainable matching engines (Daily-Wage & Professional Projects) + Evaluation."""

from dataclasses import dataclass
from datetime import date, timedelta
import json
from math import asin, cos, log2, radians, sin, sqrt
from pathlib import Path
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.config import DailyWageWeights, ProfessionalWeights, settings
from app.db.models import (
    Account,
    ClientProfile,
    EmployerProfile,
    Engagement,
    Job,
    JobSkill,
    ProfessionalProfile,
    Project,
    User,
    WorkerProfile,
    WorkerSkill,
)
from app.schemas.portal import (
    EvaluationCandidateSummary,
    EvaluationCaseResult,
    EvaluationReportResponse,
    MatchExplanationOut,
)


WEEKDAY_KEYS = ("mon", "tue", "wed", "thu", "fri", "sat", "sun")
DATA_DIR = Path(__file__).resolve().parents[1] / "data"


@dataclass(frozen=True)
class EvaluatedWorkerJobPair:
    """Computed eligibility and weighted explanation for a worker-job pair."""

    worker: WorkerProfile
    job: Job
    explanation: MatchExplanationOut


@dataclass(frozen=True)
class EvaluatedProfProjectPair:
    """Computed eligibility and weighted explanation for a professional-project pair."""

    professional: ProfessionalProfile
    project: Project
    explanation: MatchExplanationOut


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Calculate great-circle distance in km between approximate locality centroids."""
    earth_radius_km = 6371.0
    d_lat = radians(lat2 - lat1)
    d_lon = radians(lon2 - lon1)
    a = (
        sin(d_lat / 2) ** 2
        + cos(radians(lat1)) * cos(radians(lat2)) * sin(d_lon / 2) ** 2
    )
    c = 2 * asin(min(1.0, sqrt(a)))
    return round(earth_radius_km * c, 2)


def normalize_weight_dict(
    raw_weights: dict[str, float], defaults: dict[str, float]
) -> dict[str, float]:
    """Normalize custom weights (supporting 0-1 or 0-100 scale) cleanly against defaults."""
    merged = {k: max(0.0, float(raw_weights.get(k, v))) for k, v in defaults.items()}
    total = sum(merged.values())
    if total <= 0.0:
        return dict(defaults)
    return {k: round(v / total, 4) for k, v in merged.items()}


def _shifts_conflict(shift_a: str, shift_b: str) -> bool:
    if shift_a in ("full_day", "flexible") or shift_b in ("full_day", "flexible"):
        return True
    return shift_a == shift_b


def _job_covers_date(job: Job, target_date: date) -> bool:
    end_date = job.work_date + timedelta(days=max(job.duration_days, 1))
    return job.work_date <= target_date < end_date


def _booked_shifts_for_worker_on_job(
    worker: WorkerProfile,
    target_job: Job,
    accepted_engagements: list[Engagement],
) -> list[str]:
    target_dates = [
        target_job.work_date + timedelta(days=offset)
        for offset in range(max(target_job.duration_days, 1))
    ]
    conflicts: list[str] = []
    for eng in accepted_engagements:
        if eng.opportunity_type != "job" or eng.worker_id != worker.id:
            continue
        if eng.job_id == target_job.id or eng.status not in ("accepted", "completed"):
            continue
        booked_job = eng.job
        if booked_job is None or booked_job.status == "cancelled":
            continue
        for day in target_dates:
            if _job_covers_date(booked_job, day) and _shifts_conflict(
                booked_job.shift, target_job.shift
            ):
                conflicts.append(f"{booked_job.title} ({day.isoformat()})")
                break
    return conflicts


# =====================================================================
# ENGINE 1: DAILY-WAGE MATCHING (0.35S + 0.20D + 0.20W + 0.15E + 0.10A)
# =====================================================================


def _check_daily_wage_eligibility(
    worker: WorkerProfile,
    job: Job,
    distance_km: float,
    accepted_engagements: list[Engagement],
    hard_filters: dict[str, Any] | None = None,
) -> list[str]:
    """Independent hard eligibility filters for daily-wage jobs."""
    exclusions: list[str] = []
    hf = hard_filters or {}

    if job.status != "open":
        exclusions.append(f"Job is currently '{job.status}', not open")
    if worker.availability_status != "available":
        exclusions.append(f"Worker status is '{worker.availability_status}'")

    worker_skill_ids = {ws.skill_id for ws in worker.skills}
    mandatory_skills = [js.skill for js in job.required_skills if js.is_mandatory]
    missing = [sk.name for sk in mandatory_skills if sk.id not in worker_skill_ids]
    if missing:
        exclusions.append(f"Missing mandatory skill(s): {', '.join(missing)}")
    elif not mandatory_skills and job.required_skills:
        job_skill_ids = {js.skill_id for js in job.required_skills}
        worker_related = {
            slug for ws in worker.skills for slug in (ws.skill.related_slugs or [])
        }
        job_slugs = {js.skill.slug for js in job.required_skills}
        if not (worker_skill_ids & job_skill_ids) and not (worker_related & job_slugs):
            exclusions.append("No matching or related skills for this job")

    effective_max_dist = worker.travel_radius_km
    if hf.get("max_distance_km") is not None:
        effective_max_dist = min(effective_max_dist, float(hf["max_distance_km"]))
    if distance_km > effective_max_dist:
        exclusions.append(
            f"Distance {distance_km:.1f} km exceeds limit of {effective_max_dist:.0f} km"
        )

    if hf.get("max_daily_wage") is not None and worker.expected_daily_wage > int(
        hf["max_daily_wage"]
    ):
        exclusions.append(
            f"Expected wage INR {worker.expected_daily_wage} exceeds max filter INR {hf['max_daily_wage']}"
        )

    if hf.get("min_experience_years") is not None and worker.experience_years < float(
        hf["min_experience_years"]
    ):
        exclusions.append(
            f"Experience {worker.experience_years:.1f} yrs below {hf['min_experience_years']} yrs filter"
        )

    if hf.get("verified_only") and not worker.account.is_verified:
        exclusions.append("Account is not verified yet")

    start_weekday = WEEKDAY_KEYS[job.work_date.weekday()]
    if worker.available_weekdays and start_weekday not in worker.available_weekdays:
        exclusions.append(
            f"Not available on {job.work_date.strftime('%A')} ({start_weekday})"
        )

    conflicts = _booked_shifts_for_worker_on_job(worker, job, accepted_engagements)
    if conflicts:
        exclusions.append(f"Schedule conflict with {', '.join(conflicts)}")

    return exclusions


def _score_skill_fit(worker: WorkerProfile, job: Job) -> tuple[float, str]:
    worker_by_id: dict[int, WorkerSkill] = {ws.skill_id: ws for ws in worker.skills}
    worker_slugs = {ws.skill.slug for ws in worker.skills}
    worker_related = {
        slug for ws in worker.skills for slug in (ws.skill.related_slugs or [])
    }

    mandatory = [js for js in job.required_skills if js.is_mandatory]
    optional = [js for js in job.required_skills if not js.is_mandatory]

    matched_labels: list[str] = []
    if mandatory:
        mandatory_scores: list[float] = []
        for js in mandatory:
            ws = worker_by_id.get(js.skill_id)
            if ws is None:
                mandatory_scores.append(0.0)
            elif ws.is_primary or ws.years_in_skill >= 3.0:
                mandatory_scores.append(1.0)
                tag = "primary" if ws.is_primary else f"{ws.years_in_skill:.0f} yrs"
                matched_labels.append(f"{js.skill.name} ({tag})")
            else:
                mandatory_scores.append(0.75)
                matched_labels.append(f"{js.skill.name} (secondary)")
        mandatory_avg = sum(mandatory_scores) / len(mandatory_scores)
    else:
        mandatory_avg = 0.0

    optional_scores: list[float] = []
    optional_matched: list[str] = []
    for js in optional:
        if js.skill_id in worker_by_id:
            optional_scores.append(1.0)
            optional_matched.append(js.skill.name)
        elif js.skill.slug in worker_related or bool(
            set(js.skill.related_slugs or []) & worker_slugs
        ):
            optional_scores.append(0.5)
            optional_matched.append(f"related to {js.skill.name}")
        else:
            optional_scores.append(0.0)

    if mandatory and optional:
        score = 0.85 * mandatory_avg + 0.15 * (sum(optional_scores) / len(optional_scores))
    elif mandatory:
        score = mandatory_avg
    elif optional:
        score = sum(optional_scores) / len(optional_scores)
    else:
        score = 0.0

    parts: list[str] = []
    if matched_labels:
        parts.append(f"Matches mandatory {', '.join(matched_labels)}")
    if optional_matched:
        parts.append(f"plus {', '.join(optional_matched)}")
    return round(max(0.0, min(1.0, score)), 4), (
        "; ".join(parts) if parts else "No direct skill overlap"
    )


def _score_location(
    source_name: str,
    target_name: str,
    radius_km: float,
    distance_km: float,
) -> tuple[float, str]:
    radius = max(radius_km, 1.0)
    score = round(max(0.0, min(1.0, 1.0 - (distance_km / radius))), 4)
    if distance_km <= 0.1:
        reason = f"Same locality ({target_name}, ~0 km)"
    else:
        reason = (
            f"{distance_km:.1f} km from {source_name} "
            f"(within {radius_km:.0f} km radius)"
        )
    return score, reason


def _score_daily_availability(worker: WorkerProfile, job: Job) -> tuple[float, str]:
    w_shift = worker.shift_preference
    j_shift = job.shift
    if w_shift == j_shift or "flexible" in (w_shift, j_shift):
        shift_score = 1.0
        shift_desc = f"Shift matches ({j_shift.replace('_', ' ')})"
    elif w_shift == "full_day" and j_shift in ("morning", "afternoon"):
        shift_score = 0.85
        shift_desc = f"Full-day worker can cover {j_shift} shift"
    elif w_shift in ("morning", "afternoon") and j_shift == "full_day":
        shift_score = 0.50
        shift_desc = f"Prefers {w_shift} vs full-day job"
    else:
        shift_score = 0.25
        shift_desc = f"Prefers {w_shift} vs {j_shift} job"

    duration = max(job.duration_days, 1)
    if duration == 1 or not worker.available_weekdays:
        day_coverage = 1.0
        day_desc = f"available on {job.work_date.strftime('%a %d %b')}"
    else:
        covered = sum(
            1
            for offset in range(duration)
            if WEEKDAY_KEYS[(job.work_date + timedelta(days=offset)).weekday()]
            in worker.available_weekdays
        )
        day_coverage = covered / duration
        day_desc = f"available {covered}/{duration} scheduled days"

    score = round(max(0.0, min(1.0, shift_score * (0.5 + 0.5 * day_coverage))), 4)
    return score, f"{shift_desc}, {day_desc}"


def _score_worker_experience(worker: WorkerProfile) -> tuple[float, str]:
    exp_norm = min(max(worker.experience_years, 0.0) / 6.0, 1.0)
    if worker.completed_jobs_count > 0 and worker.avg_rating is not None:
        jobs_norm = min(worker.completed_jobs_count / 10.0, 1.0)
        rating_norm = max(0.0, min(worker.avg_rating / 5.0, 1.0))
        rep_norm = 0.5 * jobs_norm + 0.5 * rating_norm
        score = 0.6 * exp_norm + 0.4 * rep_norm
        reason = (
            f"{worker.experience_years:.1f} yrs exp, "
            f"{worker.completed_jobs_count} completed jobs ({worker.avg_rating:.1f}/5 rating)"
        )
    else:
        score = 0.7 * exp_norm + 0.15
        reason = f"{worker.experience_years:.1f} yrs experience (building local record)"
    return round(max(0.0, min(1.0, score)), 4), reason


def _score_wage_fit(worker: WorkerProfile, job: Job) -> tuple[float, str]:
    offered = job.daily_wage
    expected = max(worker.expected_daily_wage, 1)
    if offered >= expected:
        return 1.0, f"Pay INR {offered}/day meets expected INR {expected}/day"

    gap_ratio = (expected - offered) / expected
    if worker.wage_negotiable or job.wage_negotiable:
        if gap_ratio <= 0.15:
            score = 0.75
        elif gap_ratio <= 0.30:
            score = 0.45
        else:
            score = 0.20
        return (
            score,
            f"Pay INR {offered}/day is below expected INR {expected}/day (negotiable)",
        )

    score = 0.40 if gap_ratio <= 0.10 else 0.10
    return (
        score,
        f"Pay INR {offered}/day is below fixed expectation of INR {expected}/day",
    )


def default_daily_wage_weights_dict() -> dict[str, float]:
    d = settings.daily_wage_weights
    return {
        "skill": d.skill,
        "distance": d.distance,
        "wage": d.wage,
        "experience": d.experience,
        "availability": d.availability,
    }


def evaluate_worker_job_pair(
    worker: WorkerProfile,
    job: Job,
    accepted_engagements: list[Engagement],
    custom_weights: dict[str, float] | None = None,
    hard_filters: dict[str, Any] | None = None,
) -> EvaluatedWorkerJobPair:
    """Run all 3 daily-wage matching stages on a worker-job pair."""
    defaults = default_daily_wage_weights_dict()
    weights = (
        normalize_weight_dict(custom_weights, defaults) if custom_weights else defaults
    )

    distance_km = haversine_km(
        worker.account.user.locality.latitude,
        worker.account.user.locality.longitude,
        job.locality.latitude,
        job.locality.longitude,
    )
    exclusions = _check_daily_wage_eligibility(
        worker, job, distance_km, accepted_engagements, hard_filters=hard_filters
    )
    s_score, s_reason = _score_skill_fit(worker, job)
    d_score, d_reason = _score_location(
        worker.account.user.locality.name,
        job.locality.name,
        worker.travel_radius_km,
        distance_km,
    )
    w_score, w_reason = _score_wage_fit(worker, job)
    e_score, e_reason = _score_worker_experience(worker)
    a_score, a_reason = _score_daily_availability(worker, job)

    weighted_sum = (
        weights["skill"] * s_score
        + weights["distance"] * d_score
        + weights["wage"] * w_score
        + weights["experience"] * e_score
        + weights["availability"] * a_score
    )
    total_score = round(weighted_sum * 100.0, 1) if not exclusions else 0.0

    explanation = MatchExplanationOut(
        total_score=total_score,
        distance_km=distance_km,
        eligible=len(exclusions) == 0,
        exclusion_reasons=exclusions,
        breakdown={
            "skill": round(s_score, 3),
            "distance": round(d_score, 3),
            "wage": round(w_score, 3),
            "experience": round(e_score, 3),
            "availability": round(a_score, 3),
        },
        weights_used=weights,
        reasons=(
            [s_reason, d_reason, w_reason, e_reason, a_reason]
            if not exclusions
            else exclusions
        ),
    )
    return EvaluatedWorkerJobPair(worker=worker, job=job, explanation=explanation)


# =====================================================================
# ENGINE 2: PROFESSIONAL PROJECTS (0.25Q + 0.25Sp + 0.20E + 0.15Pf + 0.05L + 0.05F + 0.05A)
# =====================================================================


def default_professional_weights_dict() -> dict[str, float]:
    p = settings.professional_weights
    return {
        "qualification": p.qualification,
        "specialization": p.specialization,
        "experience": p.experience,
        "portfolio": p.portfolio,
        "location": p.location,
        "fee": p.fee,
        "availability": p.availability,
    }


def _load_specialization_relations() -> dict[str, set[str]]:
    with (DATA_DIR / "taxonomy.json").open("r", encoding="utf-8") as handle:
        data = json.load(handle)
    return {
        item["slug"]: set(item.get("related_slugs", []))
        for item in data.get("professional_specializations", [])
    }


def _check_professional_eligibility(
    prof: ProfessionalProfile,
    project: Project,
    distance_km: float,
    spec_relations: dict[str, set[str]],
    hard_filters: dict[str, Any] | None = None,
) -> list[str]:
    """Slide 11 hard checks: mandatory qualifications, licenses, specialization, radius, budget."""
    exclusions: list[str] = []
    hf = hard_filters or {}

    if project.status != "open":
        exclusions.append(f"Project is currently '{project.status}', not open")
    if prof.availability_status != "available":
        exclusions.append(f"Professional status is '{prof.availability_status}'")

    prof_quals = {q.strip().lower() for q in (prof.qualifications or [])}
    missing_quals = [
        q
        for q in (project.required_qualifications or [])
        if q.strip().lower() not in prof_quals
    ]
    if missing_quals:
        exclusions.append(
            f"Missing mandatory qualification(s): {', '.join(missing_quals)}"
        )

    prof_licenses = {lic.strip().lower() for lic in (prof.licenses or [])}
    missing_licenses = [
        lic
        for lic in (project.required_licenses or [])
        if lic.strip().lower() not in prof_licenses
    ]
    if missing_licenses:
        exclusions.append(
            f"Missing mandatory license(s): {', '.join(missing_licenses)}"
        )

    prof_specs = {prof.specialization, *(prof.secondary_specializations or [])}
    related = spec_relations.get(project.specialization, set())
    if project.specialization not in prof_specs and not (prof_specs & related):
        exclusions.append(
            f"Specialization '{prof.specialization}' does not match '{project.specialization}'"
        )

    effective_max_dist = prof.travel_radius_km
    if hf.get("max_distance_km") is not None:
        effective_max_dist = min(effective_max_dist, float(hf["max_distance_km"]))
    if distance_km > effective_max_dist:
        exclusions.append(
            f"Distance {distance_km:.1f} km exceeds travel limit of {effective_max_dist:.0f} km"
        )

    max_budget_limit = project.budget_max
    if hf.get("max_budget") is not None:
        max_budget_limit = min(max_budget_limit, int(hf["max_budget"]))
    if hf.get("strict_budget", True) and prof.expected_fee > int(max_budget_limit * 1.15):
        exclusions.append(
            f"Expected fee INR {prof.expected_fee:,} exceeds project ceiling INR {max_budget_limit:,}"
        )

    if hf.get("verified_only") and not prof.account.is_verified:
        exclusions.append("Account verification pending")

    return exclusions


def evaluate_professional_project_pair(
    prof: ProfessionalProfile,
    project: Project,
    accepted_engagements: list[Engagement],
    spec_relations: dict[str, set[str]],
    custom_weights: dict[str, float] | None = None,
    hard_filters: dict[str, Any] | None = None,
) -> EvaluatedProfProjectPair:
    """Run 3-stage matching for Professional Projects (7 weighted signals)."""
    defaults = default_professional_weights_dict()
    weights = (
        normalize_weight_dict(custom_weights, defaults) if custom_weights else defaults
    )

    distance_km = haversine_km(
        prof.account.user.locality.latitude,
        prof.account.user.locality.longitude,
        project.locality.latitude,
        project.locality.longitude,
    )
    exclusions = _check_professional_eligibility(
        prof, project, distance_km, spec_relations, hard_filters=hard_filters
    )

    # 1. Qualification (Q)
    req_quals = project.required_qualifications or []
    req_lics = project.required_licenses or []
    extra_creds = max(0, (len(prof.qualifications or []) - len(req_quals)) + (len(prof.licenses or []) - len(req_lics)))
    q_score = min(1.0, 0.85 + 0.08 * extra_creds)
    q_reason = (
        f"Holds {', '.join(prof.qualifications or ['Relevant degree'])}"
        + (f" & {', '.join(prof.licenses)}" if prof.licenses else "")
    )

    # 2. Specialization (Sp)
    if prof.specialization == project.specialization:
        sp_score = 1.0
        sp_reason = f"Primary specialization matches ({project.specialization.replace('_', ' ')})"
    elif project.specialization in (prof.secondary_specializations or []):
        sp_score = 0.80
        sp_reason = f"Secondary specialization covers {project.specialization.replace('_', ' ')}"
    else:
        sp_score = 0.55
        sp_reason = f"Related discipline ({prof.specialization.replace('_', ' ')})"
    pref_specs = set(project.preferred_specializations or [])
    if pref_specs & {prof.specialization, *(prof.secondary_specializations or [])}:
        sp_score = min(1.0, sp_score + 0.10)

    # 3. Experience & Track Record (E)
    exp_norm = min(prof.experience_years / 10.0, 1.0)
    proj_norm = min(prof.completed_projects_count / 12.0, 1.0)
    rating_norm = (prof.avg_rating / 5.0) if prof.avg_rating else 0.75
    e_score = round(0.5 * exp_norm + 0.25 * proj_norm + 0.25 * rating_norm, 4)
    e_reason = (
        f"{prof.experience_years:.1f} yrs exp, {prof.completed_projects_count} projects"
        + (f" ({prof.avg_rating:.1f}/5 rating)" if prof.avg_rating else "")
    )

    # 4. Portfolio Evidence (Pf)
    items = prof.portfolio_items or []
    relevant_items = [
        it
        for it in items
        if it.category == project.specialization
        or it.category in (project.preferred_specializations or [])
    ]
    pf_score = round(min(1.0, len(relevant_items) * 0.45 + len(items) * 0.20), 4)
    if len(items) == 0:
        pf_score = 0.20
    pf_reason = (
        f"{len(relevant_items)} relevant portfolio project(s) ({len(items)} total)"
        if items
        else "Portfolio items not added yet"
    )

    # 5. Location (L)
    l_score, l_reason = _score_location(
        prof.account.user.locality.name,
        project.locality.name,
        prof.travel_radius_km,
        distance_km,
    )

    # 6. Fee Compatibility (F)
    if prof.expected_fee <= project.budget_max:
        f_score = 1.0 if prof.expected_fee >= project.budget_min * 0.7 else 0.90
        f_reason = (
            f"Expected fee INR {prof.expected_fee:,} fits budget "
            f"INR {project.budget_min:,}–{project.budget_max:,}"
        )
    else:
        over_ratio = (prof.expected_fee - project.budget_max) / max(project.budget_max, 1)
        f_score = max(0.25, round(1.0 - over_ratio * 2.0, 3))
        f_reason = f"Expected fee INR {prof.expected_fee:,} slightly above INR {project.budget_max:,}"

    # 7. Availability (A)
    active_same_window = [
        eng
        for eng in accepted_engagements
        if eng.opportunity_type == "project"
        and eng.professional_id == prof.id
        and eng.project_id != project.id
        and eng.status == "accepted"
    ]
    a_score = 0.65 if active_same_window else 1.0
    a_reason = (
        "Available now with no overlapping accepted project"
        if not active_same_window
        else f"Currently active on {len(active_same_window)} accepted project(s)"
    )

    weighted_sum = (
        weights["qualification"] * q_score
        + weights["specialization"] * sp_score
        + weights["experience"] * e_score
        + weights["portfolio"] * pf_score
        + weights["location"] * l_score
        + weights["fee"] * f_score
        + weights["availability"] * a_score
    )
    total_score = round(weighted_sum * 100.0, 1) if not exclusions else 0.0

    explanation = MatchExplanationOut(
        total_score=total_score,
        distance_km=distance_km,
        eligible=len(exclusions) == 0,
        exclusion_reasons=exclusions,
        breakdown={
            "qualification": round(q_score, 3),
            "specialization": round(sp_score, 3),
            "experience": round(e_score, 3),
            "portfolio": round(pf_score, 3),
            "location": round(l_score, 3),
            "fee": round(f_score, 3),
            "availability": round(a_score, 3),
        },
        weights_used=weights,
        reasons=(
            [q_reason, sp_reason, e_reason, pf_reason, l_reason, f_reason, a_reason]
            if not exclusions
            else exclusions
        ),
    )
    return EvaluatedProfProjectPair(
        professional=prof, project=project, explanation=explanation
    )


# =====================================================================
# LOADERS & RANKING ORCHESTRATION
# =====================================================================


def _load_workers_full(db: Session) -> list[WorkerProfile]:
    stmt = select(WorkerProfile).options(
        selectinload(WorkerProfile.account)
        .selectinload(Account.user)
        .selectinload(User.locality),
        selectinload(WorkerProfile.skills).selectinload(WorkerSkill.skill),
    )
    return list(db.scalars(stmt).all())


def _load_jobs_full(db: Session, only_open: bool = True) -> list[Job]:
    stmt = select(Job).options(
        selectinload(Job.employer)
        .selectinload(EmployerProfile.account)
        .selectinload(Account.user)
        .selectinload(User.locality),
        selectinload(Job.locality),
        selectinload(Job.required_skills).selectinload(JobSkill.skill),
        selectinload(Job.engagements),
    )
    if only_open:
        stmt = stmt.where(Job.status == "open")
    return list(db.scalars(stmt).all())


def _load_professionals_full(db: Session) -> list[ProfessionalProfile]:
    stmt = select(ProfessionalProfile).options(
        selectinload(ProfessionalProfile.account)
        .selectinload(Account.user)
        .selectinload(User.locality),
        selectinload(ProfessionalProfile.portfolio_items),
    )
    return list(db.scalars(stmt).all())


def _load_projects_full(db: Session, only_open: bool = True) -> list[Project]:
    stmt = select(Project).options(
        selectinload(Project.client)
        .selectinload(ClientProfile.account)
        .selectinload(Account.user)
        .selectinload(User.locality),
        selectinload(Project.locality),
        selectinload(Project.engagements),
    )
    if only_open:
        stmt = stmt.where(Project.status == "open")
    return list(db.scalars(stmt).all())


def _load_accepted_engagements(db: Session) -> list[Engagement]:
    stmt = (
        select(Engagement)
        .where(Engagement.status.in_(["accepted", "completed"]))
        .options(selectinload(Engagement.job), selectinload(Engagement.project))
    )
    return list(db.scalars(stmt).all())


def rank_workers_for_job(
    db: Session,
    job: Job,
    custom_weights: dict[str, float] | None = None,
    hard_filters: dict[str, Any] | None = None,
) -> tuple[list[EvaluatedWorkerJobPair], list[EvaluatedWorkerJobPair]]:
    workers = _load_workers_full(db)
    accepted = _load_accepted_engagements(db)
    eligible: list[EvaluatedWorkerJobPair] = []
    excluded: list[EvaluatedWorkerJobPair] = []
    for worker in workers:
        evaluated = evaluate_worker_job_pair(
            worker,
            job,
            accepted,
            custom_weights=custom_weights,
            hard_filters=hard_filters,
        )
        (eligible if evaluated.explanation.eligible else excluded).append(evaluated)

    eligible.sort(
        key=lambda item: (
            -item.explanation.total_score,
            item.explanation.distance_km,
            -item.worker.experience_years,
        )
    )
    excluded.sort(key=lambda item: item.explanation.distance_km)
    return eligible, excluded


def rank_jobs_for_worker(
    db: Session,
    worker: WorkerProfile,
    custom_weights: dict[str, float] | None = None,
    hard_filters: dict[str, Any] | None = None,
    sector: str | None = None,
    min_wage: int | None = None,
    search: str | None = None,
) -> tuple[list[EvaluatedWorkerJobPair], list[EvaluatedWorkerJobPair]]:
    jobs = _load_jobs_full(db, only_open=True)
    accepted = _load_accepted_engagements(db)
    eligible: list[EvaluatedWorkerJobPair] = []
    excluded: list[EvaluatedWorkerJobPair] = []
    q = (search or "").strip().lower()
    for job in jobs:
        if sector and job.sector != sector:
            continue
        if min_wage is not None and job.daily_wage < min_wage:
            continue
        if q and q not in job.title.lower() and q not in (job.description or "").lower() and q not in job.locality.name.lower():
            continue
        evaluated = evaluate_worker_job_pair(
            worker,
            job,
            accepted,
            custom_weights=custom_weights,
            hard_filters=hard_filters,
        )
        (eligible if evaluated.explanation.eligible else excluded).append(evaluated)

    eligible.sort(
        key=lambda item: (
            -item.explanation.total_score,
            item.explanation.distance_km,
            -item.job.daily_wage,
        )
    )
    excluded.sort(key=lambda item: item.explanation.distance_km)
    return eligible, excluded


def rank_professionals_for_project(
    db: Session,
    project: Project,
    custom_weights: dict[str, float] | None = None,
    hard_filters: dict[str, Any] | None = None,
) -> tuple[list[EvaluatedProfProjectPair], list[EvaluatedProfProjectPair]]:
    professionals = _load_professionals_full(db)
    accepted = _load_accepted_engagements(db)
    spec_relations = _load_specialization_relations()

    eligible: list[EvaluatedProfProjectPair] = []
    excluded: list[EvaluatedProfProjectPair] = []
    for prof in professionals:
        evaluated = evaluate_professional_project_pair(
            prof,
            project,
            accepted,
            spec_relations,
            custom_weights=custom_weights,
            hard_filters=hard_filters,
        )
        (eligible if evaluated.explanation.eligible else excluded).append(evaluated)

    eligible.sort(
        key=lambda item: (
            -item.explanation.total_score,
            item.explanation.distance_km,
            -item.professional.experience_years,
        )
    )
    excluded.sort(key=lambda item: item.explanation.distance_km)
    return eligible, excluded


def rank_projects_for_professional(
    db: Session,
    prof: ProfessionalProfile,
    custom_weights: dict[str, float] | None = None,
    hard_filters: dict[str, Any] | None = None,
    specialization: str | None = None,
    search: str | None = None,
) -> tuple[list[EvaluatedProfProjectPair], list[EvaluatedProfProjectPair]]:
    projects = _load_projects_full(db, only_open=True)
    accepted = _load_accepted_engagements(db)
    spec_relations = _load_specialization_relations()

    eligible: list[EvaluatedProfProjectPair] = []
    excluded: list[EvaluatedProfProjectPair] = []
    q = (search or "").strip().lower()
    for project in projects:
        if specialization and project.specialization != specialization:
            continue
        if q and q not in project.title.lower() and q not in project.scope_summary.lower() and q not in project.locality.name.lower():
            continue
        evaluated = evaluate_professional_project_pair(
            prof,
            project,
            accepted,
            spec_relations,
            custom_weights=custom_weights,
            hard_filters=hard_filters,
        )
        (eligible if evaluated.explanation.eligible else excluded).append(evaluated)

    eligible.sort(
        key=lambda item: (
            -item.explanation.total_score,
            item.explanation.distance_km,
            -item.project.budget_max,
        )
    )
    excluded.sort(key=lambda item: item.explanation.distance_km)
    return eligible, excluded


# =====================================================================
# EVALUATION (Precision@K, NDCG@K, Baseline vs. Weighted across both engines)
# =====================================================================


def _compute_ndcg_at_k(
    ranked_names: list[str],
    top_expected: str,
    relevant_names: set[str],
    k: int = 3,
) -> float:
    """Compute NDCG@K with graded relevance (2 for expected top #1, 1 for relevant)."""
    def _rel(name: str) -> int:
        if name == top_expected:
            return 2
        if name in relevant_names:
            return 1
        return 0

    dcg = sum(
        _rel(name) / log2(idx + 2) for idx, name in enumerate(ranked_names[:k])
    )
    ideal_rels = sorted(
        [_rel(name) for name in ({top_expected} | relevant_names)], reverse=True
    )[:k]
    idcg = sum(rel / log2(idx + 2) for idx, rel in enumerate(ideal_rels))
    if idcg <= 0.0:
        return 0.0
    return round(dcg / idcg, 3)


def _baseline_rank_workers(job: Job, workers: list[WorkerProfile]) -> list[tuple[WorkerProfile, float]]:
    mandatory_ids = {js.skill_id for js in job.required_skills if js.is_mandatory}
    candidates: list[tuple[WorkerProfile, float]] = []
    for worker in workers:
        if worker.availability_status != "available":
            continue
        if mandatory_ids and not mandatory_ids.issubset({ws.skill_id for ws in worker.skills}):
            continue
        dist = haversine_km(
            worker.account.user.locality.latitude,
            worker.account.user.locality.longitude,
            job.locality.latitude,
            job.locality.longitude,
        )
        if dist <= worker.travel_radius_km:
            candidates.append((worker, dist))
    candidates.sort(key=lambda pair: (pair[1], pair[0].id))
    return candidates


def _baseline_rank_professionals(
    project: Project,
    professionals: list[ProfessionalProfile],
    spec_relations: dict[str, set[str]],
) -> list[tuple[ProfessionalProfile, float]]:
    """Naive baseline: specialization overlap + distance only (ignores licenses/qualifications)."""
    candidates: list[tuple[ProfessionalProfile, float]] = []
    related = spec_relations.get(project.specialization, set())
    for prof in professionals:
        if prof.availability_status != "available":
            continue
        specs = {prof.specialization, *(prof.secondary_specializations or [])}
        if project.specialization not in specs and not (specs & related):
            continue
        dist = haversine_km(
            prof.account.user.locality.latitude,
            prof.account.user.locality.longitude,
            project.locality.latitude,
            project.locality.longitude,
        )
        candidates.append((prof, dist))
    candidates.sort(key=lambda pair: (pair[1], pair[0].expected_fee))
    return candidates


def evaluate_matching_vs_baseline(db: Session) -> EvaluationReportResponse:
    """Evaluate Daily-Wage & Professional matching engines using Precision@3 and NDCG@3."""
    with (DATA_DIR / "seed_data.json").open("r", encoding="utf-8") as handle:
        seed_payload: dict[str, Any] = json.load(handle)

    worker_name_by_key = {w["key"]: w["name"] for w in seed_payload.get("workers", [])}
    job_title_by_key = {j["key"]: j["title"] for j in seed_payload.get("jobs", [])}
    prof_name_by_key = {p["key"]: p["name"] for p in seed_payload.get("professionals", [])}
    proj_title_by_key = {p["key"]: p["title"] for p in seed_payload.get("projects", [])}

    workers = _load_workers_full(db)
    jobs_by_title = {j.title: j for j in _load_jobs_full(db, only_open=False)}
    professionals = _load_professionals_full(db)
    projects_by_title = {p.title: p for p in _load_projects_full(db, only_open=False)}
    accepted = _load_accepted_engagements(db)
    spec_relations = _load_specialization_relations()

    cases: list[EvaluationCaseResult] = []

    for case in seed_payload.get("evaluation_cases", []):
        job = jobs_by_title.get(job_title_by_key.get(case["job_key"], ""))
        if job is None:
            continue
        expected_top = worker_name_by_key[case["expected_top_worker"]]
        rel_keys = case.get("expected_relevant_workers", [case["expected_top_worker"]])
        relevant_names = {worker_name_by_key[k] for k in rel_keys if k in worker_name_by_key}
        excluded_names = {
            worker_name_by_key[k]
            for k in case.get("expected_excluded_workers", [])
            if k in worker_name_by_key
        }

        b_ranked = _baseline_rank_workers(job, workers)
        pairs = [evaluate_worker_job_pair(w, job, accepted) for w in workers]
        e_ranked = sorted(
            [p for p in pairs if p.explanation.eligible],
            key=lambda item: (-item.explanation.total_score, item.explanation.distance_km),
        )
        e_excluded = {p.worker.account.user.full_name for p in pairs if not p.explanation.eligible}

        b_top3 = [
            EvaluationCandidateSummary(
                candidate_name=w.account.user.full_name,
                distance_km=dist,
                score=None,
                reasons=[f"Distance-only sort: {dist:.1f} km"],
            )
            for w, dist in b_ranked[:3]
        ]
        e_top3 = [
            EvaluationCandidateSummary(
                candidate_name=p.worker.account.user.full_name,
                distance_km=p.explanation.distance_km,
                score=p.explanation.total_score,
                reasons=p.explanation.reasons[:2],
            )
            for p in e_ranked[:3]
        ]
        b_names = [c.candidate_name for c in b_top3]
        e_names = [c.candidate_name for c in e_top3]
        b_denom = max(min(3, len(relevant_names), len(b_names) or 3), 1)
        e_denom = max(min(3, len(relevant_names), len(e_names) or 3), 1)

        cases.append(
            EvaluationCaseResult(
                context="daily_wage",
                name=case["name"],
                opportunity_title=job.title,
                expected_top_candidate=expected_top,
                baseline_top_candidate=b_names[0] if b_names else None,
                engine_top_candidate=e_names[0] if e_names else None,
                baseline_top1_hit=(b_names[0] == expected_top) if b_names else False,
                engine_top1_hit=(e_names[0] == expected_top) if e_names else False,
                baseline_precision_at_3=round(sum(1 for n in b_names if n in relevant_names) / b_denom, 3),
                engine_precision_at_3=round(sum(1 for n in e_names if n in relevant_names) / e_denom, 3),
                baseline_ndcg_at_3=_compute_ndcg_at_k(b_names, expected_top, relevant_names, 3),
                engine_ndcg_at_3=_compute_ndcg_at_k(e_names, expected_top, relevant_names, 3),
                expected_exclusions_verified=excluded_names.issubset(e_excluded),
                baseline_top_3=b_top3,
                engine_top_3=e_top3,
                notes=case.get("notes", ""),
            )
        )

    for case in seed_payload.get("project_evaluation_cases", []):
        project = projects_by_title.get(proj_title_by_key.get(case["project_key"], ""))
        if project is None:
            continue
        expected_top = prof_name_by_key[case["expected_top_professional"]]
        rel_keys = case.get(
            "expected_relevant_professionals", [case["expected_top_professional"]]
        )
        relevant_names = {prof_name_by_key[k] for k in rel_keys if k in prof_name_by_key}
        excluded_names = {
            prof_name_by_key[k]
            for k in case.get("expected_excluded_professionals", [])
            if k in prof_name_by_key
        }

        b_ranked = _baseline_rank_professionals(project, professionals, spec_relations)
        pairs = [
            evaluate_professional_project_pair(pr, project, accepted, spec_relations)
            for pr in professionals
        ]
        e_ranked = sorted(
            [p for p in pairs if p.explanation.eligible],
            key=lambda item: (-item.explanation.total_score, item.explanation.distance_km),
        )
        e_excluded = {
            p.professional.account.user.full_name
            for p in pairs
            if not p.explanation.eligible
        }

        b_top3 = [
            EvaluationCandidateSummary(
                candidate_name=pr.account.user.full_name,
                distance_km=dist,
                score=None,
                reasons=[f"Baseline (no credential filter): {dist:.1f} km"],
            )
            for pr, dist in b_ranked[:3]
        ]
        e_top3 = [
            EvaluationCandidateSummary(
                candidate_name=p.professional.account.user.full_name,
                distance_km=p.explanation.distance_km,
                score=p.explanation.total_score,
                reasons=p.explanation.reasons[:2],
            )
            for p in e_ranked[:3]
        ]
        b_names = [c.candidate_name for c in b_top3]
        e_names = [c.candidate_name for c in e_top3]
        b_denom = max(min(3, len(relevant_names), len(b_names) or 3), 1)
        e_denom = max(min(3, len(relevant_names), len(e_names) or 3), 1)

        cases.append(
            EvaluationCaseResult(
                context="professional_project",
                name=case["name"],
                opportunity_title=project.title,
                expected_top_candidate=expected_top,
                baseline_top_candidate=b_names[0] if b_names else None,
                engine_top_candidate=e_names[0] if e_names else None,
                baseline_top1_hit=(b_names[0] == expected_top) if b_names else False,
                engine_top1_hit=(e_names[0] == expected_top) if e_names else False,
                baseline_precision_at_3=round(sum(1 for n in b_names if n in relevant_names) / b_denom, 3),
                engine_precision_at_3=round(sum(1 for n in e_names if n in relevant_names) / e_denom, 3),
                baseline_ndcg_at_3=_compute_ndcg_at_k(b_names, expected_top, relevant_names, 3),
                engine_ndcg_at_3=_compute_ndcg_at_k(e_names, expected_top, relevant_names, 3),
                expected_exclusions_verified=excluded_names.issubset(e_excluded),
                baseline_top_3=b_top3,
                engine_top_3=e_top3,
                notes=case.get("notes", ""),
            )
        )

    total = len(cases)
    div = max(total, 1)
    return EvaluationReportResponse(
        total_cases=total,
        baseline_top1_accuracy=round(sum(int(c.baseline_top1_hit) for c in cases) / div, 3),
        engine_top1_accuracy=round(sum(int(c.engine_top1_hit) for c in cases) / div, 3),
        baseline_mean_precision_at_3=round(sum(c.baseline_precision_at_3 for c in cases) / div, 3),
        engine_mean_precision_at_3=round(sum(c.engine_precision_at_3 for c in cases) / div, 3),
        baseline_mean_ndcg_at_3=round(sum(c.baseline_ndcg_at_3 for c in cases) / div, 3),
        engine_mean_ndcg_at_3=round(sum(c.engine_ndcg_at_3 for c in cases) / div, 3),
        exclusion_check_rate=round(sum(int(c.expected_exclusions_verified) for c in cases) / div, 3),
        cases=cases,
    )
