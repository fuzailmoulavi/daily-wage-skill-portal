"""Three-stage explainable matching engine and baseline evaluation comparator."""

from dataclasses import dataclass
from datetime import date, timedelta
import json
from math import asin, cos, radians, sin, sqrt
from pathlib import Path
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.config import MatchingWeights, settings
from app.db.models import (
    EmployerProfile,
    Engagement,
    Job,
    JobSkill,
    Skill,
    User,
    WorkerProfile,
    WorkerSkill,
)
from app.schemas.portal import (
    EvaluationCandidateSummary,
    EvaluationCaseResult,
    EvaluationReportResponse,
    MatchExplanationOut,
    ScoreBreakdown,
)


WEEKDAY_KEYS = ("mon", "tue", "wed", "thu", "fri", "sat", "sun")
DATA_DIR = Path(__file__).resolve().parents[1] / "data"


@dataclass(frozen=True)
class EvaluatedPair:
    """Computed eligibility and weighted match explanation for a worker-job pair."""

    worker: WorkerProfile
    job: Job
    explanation: MatchExplanationOut


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Calculate great-circle distance in kilometers between two approximate points."""
    earth_radius_km = 6371.0
    d_lat = radians(lat2 - lat1)
    d_lon = radians(lon2 - lon1)
    a = (
        sin(d_lat / 2) ** 2
        + cos(radians(lat1)) * cos(radians(lat2)) * sin(d_lon / 2) ** 2
    )
    c = 2 * asin(min(1.0, sqrt(a)))
    return round(earth_radius_km * c, 2)


def _shifts_conflict(shift_a: str, shift_b: str) -> bool:
    """Return True when two work shifts on the same date cannot both be worked."""
    if shift_a in ("full_day", "flexible") or shift_b in ("full_day", "flexible"):
        return True
    return shift_a == shift_b


def _job_covers_date(job: Job, target_date: date) -> bool:
    """Return True if target_date falls within [work_date, work_date + duration_days)."""
    end_date = job.work_date + timedelta(days=max(job.duration_days, 1))
    return job.work_date <= target_date < end_date


def _booked_shifts_for_worker_on_job(
    worker: WorkerProfile,
    target_job: Job,
    accepted_engagements: list[Engagement],
) -> list[str]:
    """Find conflicting shifts already accepted by worker across target_job's date span."""
    target_dates = [
        target_job.work_date + timedelta(days=offset)
        for offset in range(max(target_job.duration_days, 1))
    ]
    conflicts: list[str] = []
    for eng in accepted_engagements:
        if eng.worker_id != worker.id or eng.job_id == target_job.id:
            continue
        if eng.status not in ("accepted", "completed"):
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


def _check_eligibility(
    worker: WorkerProfile,
    job: Job,
    distance_km: float,
    accepted_engagements: list[Engagement],
) -> list[str]:
    """Step 1: Verify mandatory skills, travel radius, availability status, and date conflicts."""
    exclusions: list[str] = []

    if job.status != "open":
        exclusions.append(f"Job is currently '{job.status}', not open")

    if worker.availability_status != "available":
        exclusions.append(f"Worker status is '{worker.availability_status}'")

    worker_skill_ids = {ws.skill_id for ws in worker.skills}
    mandatory_skills = [js.skill for js in job.required_skills if js.is_mandatory]
    missing_mandatory = [
        sk.name for sk in mandatory_skills if sk.id not in worker_skill_ids
    ]
    if missing_mandatory:
        exclusions.append(
            f"Missing mandatory skill(s): {', '.join(missing_mandatory)}"
        )
    elif not mandatory_skills and job.required_skills:
        # When a job lists only preferred skills, require at least one overlapping or related skill.
        job_skill_ids = {js.skill_id for js in job.required_skills}
        worker_related_slugs = {
            slug
            for ws in worker.skills
            for slug in (ws.skill.related_slugs or [])
        }
        job_slugs = {js.skill.slug for js in job.required_skills}
        if not (worker_skill_ids & job_skill_ids) and not (
            worker_related_slugs & job_slugs
        ):
            exclusions.append("No matching or related skills for this job")

    if distance_km > worker.travel_radius_km:
        exclusions.append(
            f"Distance {distance_km:.1f} km exceeds travel radius of {worker.travel_radius_km:.0f} km"
        )

    start_weekday = WEEKDAY_KEYS[job.work_date.weekday()]
    if worker.available_weekdays and start_weekday not in worker.available_weekdays:
        exclusions.append(
            f"Not available on {job.work_date.strftime('%A')} ({start_weekday})"
        )

    conflicts = _booked_shifts_for_worker_on_job(worker, job, accepted_engagements)
    if conflicts:
        exclusions.append(f"Schedule conflict with {', '.join(conflicts)}")

    return exclusions


def _score_skill_fit(
    worker: WorkerProfile,
    job: Job,
) -> tuple[float, str]:
    """Compute S in [0.0, 1.0] based on mandatory, primary, optional, and related skills."""
    worker_by_id: dict[int, WorkerSkill] = {ws.skill_id: ws for ws in worker.skills}
    worker_slugs = {ws.skill.slug for ws in worker.skills}
    worker_related_slugs = {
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
        elif js.skill.slug in worker_related_slugs or bool(
            set(js.skill.related_slugs or []) & worker_slugs
        ):
            optional_scores.append(0.5)
            optional_matched.append(f"related to {js.skill.name}")
        else:
            optional_scores.append(0.0)

    if mandatory and optional:
        optional_avg = sum(optional_scores) / len(optional_scores)
        score = 0.85 * mandatory_avg + 0.15 * optional_avg
    elif mandatory:
        score = mandatory_avg
    elif optional:
        score = sum(optional_scores) / len(optional_scores)
    else:
        score = 0.0

    score = round(max(0.0, min(1.0, score)), 4)
    reason_parts: list[str] = []
    if matched_labels:
        reason_parts.append(f"Matches mandatory {', '.join(matched_labels)}")
    if optional_matched:
        reason_parts.append(f"plus {', '.join(optional_matched)}")
    if not reason_parts:
        reason_parts.append("No direct skill overlap")
    return score, "; ".join(reason_parts)


def _score_location(
    worker: WorkerProfile,
    job: Job,
    distance_km: float,
) -> tuple[float, str]:
    """Compute L in [0.0, 1.0] using approximate locality distance within travel radius."""
    radius = max(worker.travel_radius_km, 1.0)
    score = round(max(0.0, min(1.0, 1.0 - (distance_km / radius))), 4)
    if distance_km <= 0.1:
        reason = f"Same locality ({job.locality.name}, ~0 km)"
    else:
        reason = (
            f"{distance_km:.1f} km from {worker.user.locality.name} "
            f"(within {worker.travel_radius_km:.0f} km radius)"
        )
    return score, reason


def _score_availability(
    worker: WorkerProfile,
    job: Job,
) -> tuple[float, str]:
    """Compute A in [0.0, 1.0] from shift alignment and multi-day weekday coverage."""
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


def _score_experience(worker: WorkerProfile) -> tuple[float, str]:
    """Compute E in [0.0, 1.0] combining experience years and completed-job reputation."""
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
        reason = f"{worker.experience_years:.1f} yrs experience (building local track record)"
    return round(max(0.0, min(1.0, score)), 4), reason


def _score_wage(worker: WorkerProfile, job: Job) -> tuple[float, str]:
    """Compute W in [0.0, 1.0] comparing offered daily wage against worker expectation."""
    offered = job.daily_wage
    expected = max(worker.expected_daily_wage, 1)
    if offered >= expected:
        return (
            1.0,
            f"Pay INR {offered}/day meets expected INR {expected}/day",
        )

    gap_ratio = (expected - offered) / expected
    negotiable = worker.wage_negotiable or job.wage_negotiable
    if negotiable:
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


def evaluate_worker_job_pair(
    worker: WorkerProfile,
    job: Job,
    accepted_engagements: list[Engagement],
    weights: MatchingWeights | None = None,
) -> EvaluatedPair:
    """Run all 3 matching stages (eligibility, weighted ranking, explanation) on one pair."""
    w = weights or settings.matching_weights
    distance_km = haversine_km(
        worker.user.locality.latitude,
        worker.user.locality.longitude,
        job.locality.latitude,
        job.locality.longitude,
    )

    exclusions = _check_eligibility(worker, job, distance_km, accepted_engagements)
    skill_s, skill_reason = _score_skill_fit(worker, job)
    loc_l, loc_reason = _score_location(worker, job, distance_km)
    avail_a, avail_reason = _score_availability(worker, job)
    exp_e, exp_reason = _score_experience(worker)
    wage_w, wage_reason = _score_wage(worker, job)

    weighted_sum = (
        w.skill * skill_s
        + w.location * loc_l
        + w.availability * avail_a
        + w.experience * exp_e
        + w.wage * wage_w
    )
    total_score = round(weighted_sum * 100.0, 1) if not exclusions else 0.0

    reasons = (
        [skill_reason, loc_reason, avail_reason, exp_reason, wage_reason]
        if not exclusions
        else exclusions
    )

    explanation = MatchExplanationOut(
        total_score=total_score,
        distance_km=distance_km,
        eligible=len(exclusions) == 0,
        exclusion_reasons=exclusions,
        breakdown=ScoreBreakdown(
            skill=round(skill_s, 3),
            location=round(loc_l, 3),
            availability=round(avail_a, 3),
            experience=round(exp_e, 3),
            wage=round(wage_w, 3),
        ),
        reasons=reasons,
    )
    return EvaluatedPair(worker=worker, job=job, explanation=explanation)


def _load_workers_full(db: Session) -> list[WorkerProfile]:
    """Load all workers with locality, user, and skill taxonomy relationships."""
    stmt = select(WorkerProfile).options(
        selectinload(WorkerProfile.user).selectinload(User.locality),
        selectinload(WorkerProfile.skills).selectinload(WorkerSkill.skill),
    )
    return list(db.scalars(stmt).all())


def _load_jobs_full(db: Session, only_open: bool = True) -> list[Job]:
    """Load jobs with employer, locality, and required skill relationships."""
    stmt = select(Job).options(
        selectinload(Job.employer).selectinload(EmployerProfile.user),
        selectinload(Job.locality),
        selectinload(Job.required_skills).selectinload(JobSkill.skill),
        selectinload(Job.engagements),
    )
    if only_open:
        stmt = stmt.where(Job.status == "open")
    return list(db.scalars(stmt).all())


def _load_accepted_engagements(db: Session) -> list[Engagement]:
    """Load active/completed engagements with their jobs for date-conflict checks."""
    stmt = (
        select(Engagement)
        .where(Engagement.status.in_(["accepted", "completed"]))
        .options(selectinload(Engagement.job))
    )
    return list(db.scalars(stmt).all())


def rank_workers_for_job(
    db: Session,
    job: Job,
    weights: MatchingWeights | None = None,
) -> tuple[list[EvaluatedPair], list[EvaluatedPair]]:
    """Return (eligible_ranked, excluded_diagnostics) workers for a given job."""
    workers = _load_workers_full(db)
    accepted = _load_accepted_engagements(db)

    eligible: list[EvaluatedPair] = []
    excluded: list[EvaluatedPair] = []
    for worker in workers:
        evaluated = evaluate_worker_job_pair(worker, job, accepted, weights=weights)
        if evaluated.explanation.eligible:
            eligible.append(evaluated)
        else:
            excluded.append(evaluated)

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
    weights: MatchingWeights | None = None,
    sector: str | None = None,
    min_wage: int | None = None,
) -> tuple[list[EvaluatedPair], list[EvaluatedPair]]:
    """Return (eligible_ranked, excluded_diagnostics) open jobs for a given worker."""
    jobs = _load_jobs_full(db, only_open=True)
    accepted = _load_accepted_engagements(db)

    eligible: list[EvaluatedPair] = []
    excluded: list[EvaluatedPair] = []
    for job in jobs:
        if sector and job.sector != sector:
            continue
        if min_wage is not None and job.daily_wage < min_wage:
            continue
        evaluated = evaluate_worker_job_pair(worker, job, accepted, weights=weights)
        if evaluated.explanation.eligible:
            eligible.append(evaluated)
        else:
            excluded.append(evaluated)

    eligible.sort(
        key=lambda item: (
            -item.explanation.total_score,
            item.explanation.distance_km,
            -item.job.daily_wage,
        )
    )
    excluded.sort(key=lambda item: item.explanation.distance_km)
    return eligible, excluded


def _baseline_rank_workers_for_job(
    job: Job,
    workers: list[WorkerProfile],
) -> list[tuple[WorkerProfile, float]]:
    """Baseline: simple mandatory-skill + radius + available filter sorted by distance only."""
    mandatory_ids = {js.skill_id for js in job.required_skills if js.is_mandatory}
    candidates: list[tuple[WorkerProfile, float]] = []
    for worker in workers:
        if worker.availability_status != "available":
            continue
        worker_skill_ids = {ws.skill_id for ws in worker.skills}
        if mandatory_ids and not mandatory_ids.issubset(worker_skill_ids):
            continue
        dist = haversine_km(
            worker.user.locality.latitude,
            worker.user.locality.longitude,
            job.locality.latitude,
            job.locality.longitude,
        )
        if dist <= worker.travel_radius_km:
            candidates.append((worker, dist))

    candidates.sort(key=lambda pair: (pair[1], pair[0].id))
    return candidates


def evaluate_matching_vs_baseline(db: Session) -> EvaluationReportResponse:
    """Compare weighted explainable matching against the distance-only baseline on test cases."""
    seed_path = DATA_DIR / "seed_data.json"
    with seed_path.open("r", encoding="utf-8") as handle:
        seed_payload: dict[str, Any] = json.load(handle)

    eval_cases = seed_payload.get("evaluation_cases", [])
    worker_name_by_key = {w["key"]: w["name"] for w in seed_payload.get("workers", [])}
    job_title_by_key = {j["key"]: j["title"] for j in seed_payload.get("jobs", [])}

    workers = _load_workers_full(db)
    jobs_by_title = {job.title: job for job in _load_jobs_full(db, only_open=False)}
    accepted = _load_accepted_engagements(db)

    results: list[EvaluationCaseResult] = []
    baseline_hits = 0
    engine_hits = 0
    baseline_p3_sum = 0.0
    engine_p3_sum = 0.0
    exclusion_verified_count = 0

    for case in eval_cases:
        job_title = job_title_by_key.get(case["job_key"], "")
        job = jobs_by_title.get(job_title)
        if job is None:
            continue

        expected_top = worker_name_by_key[case["expected_top_worker"]]
        relevant_keys = case.get("expected_relevant_workers", [case["expected_top_worker"]])
        relevant_names = {worker_name_by_key[k] for k in relevant_keys if k in worker_name_by_key}
        excluded_names = {
            worker_name_by_key[k]
            for k in case.get("expected_excluded_workers", [])
            if k in worker_name_by_key
        }

        baseline_ranked = _baseline_rank_workers_for_job(job, workers)
        engine_pairs = [
            evaluate_worker_job_pair(w, job, accepted) for w in workers
        ]
        engine_eligible = sorted(
            [p for p in engine_pairs if p.explanation.eligible],
            key=lambda item: (
                -item.explanation.total_score,
                item.explanation.distance_km,
            ),
        )
        engine_excluded_names = {
            p.worker.user.name for p in engine_pairs if not p.explanation.eligible
        }

        baseline_top_3 = [
            EvaluationCandidateSummary(
                worker_name=w.user.name,
                distance_km=dist,
                score=None,
                reasons=[f"Distance-only sort: {dist:.1f} km"],
            )
            for w, dist in baseline_ranked[:3]
        ]
        engine_top_3 = [
            EvaluationCandidateSummary(
                worker_name=p.worker.user.name,
                distance_km=p.explanation.distance_km,
                score=p.explanation.total_score,
                reasons=p.explanation.reasons[:2],
            )
            for p in engine_eligible[:3]
        ]

        baseline_top_name = baseline_top_3[0].worker_name if baseline_top_3 else None
        engine_top_name = engine_top_3[0].worker_name if engine_top_3 else None

        b_hit = baseline_top_name == expected_top
        e_hit = engine_top_name == expected_top
        baseline_hits += int(b_hit)
        engine_hits += int(e_hit)

        b_denom = max(min(3, len(relevant_names), len(baseline_top_3) or 3), 1)
        e_denom = max(min(3, len(relevant_names), len(engine_top_3) or 3), 1)
        b_p3 = round(
            sum(1 for c in baseline_top_3 if c.worker_name in relevant_names) / b_denom,
            3,
        )
        e_p3 = round(
            sum(1 for c in engine_top_3 if c.worker_name in relevant_names) / e_denom,
            3,
        )
        baseline_p3_sum += b_p3
        engine_p3_sum += e_p3

        excl_ok = excluded_names.issubset(engine_excluded_names)
        exclusion_verified_count += int(excl_ok)

        results.append(
            EvaluationCaseResult(
                name=case["name"],
                job_title=job.title,
                expected_top_worker=expected_top,
                baseline_top_worker=baseline_top_name,
                engine_top_worker=engine_top_name,
                baseline_top1_hit=b_hit,
                engine_top1_hit=e_hit,
                baseline_precision_at_3=b_p3,
                engine_precision_at_3=e_p3,
                expected_exclusions_verified=excl_ok,
                baseline_top_3=baseline_top_3,
                engine_top_3=engine_top_3,
                notes=case.get("notes", ""),
            )
        )

    total = len(results)
    divisor = max(total, 1)
    return EvaluationReportResponse(
        total_cases=total,
        baseline_top1_accuracy=round(baseline_hits / divisor, 3),
        engine_top1_accuracy=round(engine_hits / divisor, 3),
        baseline_mean_precision_at_3=round(baseline_p3_sum / divisor, 3),
        engine_mean_precision_at_3=round(engine_p3_sum / divisor, 3),
        exclusion_check_rate=round(exclusion_verified_count / divisor, 3),
        cases=results,
    )
