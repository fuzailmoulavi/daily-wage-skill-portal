"""Unit and scenario tests for the 3-stage explainable matching engine."""

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.db.models import EmployerProfile, Job, JobSkill, User, WorkerProfile
from app.services.matching import (
    evaluate_matching_vs_baseline,
    haversine_km,
    rank_jobs_for_worker,
    rank_workers_for_job,
)


def _get_job_by_title(db: Session, title: str) -> Job:
    stmt = (
        select(Job)
        .where(Job.title == title)
        .options(
            selectinload(Job.employer).selectinload(EmployerProfile.user),
            selectinload(Job.locality),
            selectinload(Job.required_skills).selectinload(JobSkill.skill),
            selectinload(Job.engagements),
        )
    )
    job = db.scalar(stmt)
    assert job is not None
    return job


def _get_worker_by_name(db: Session, name: str) -> WorkerProfile:
    stmt = (
        select(WorkerProfile)
        .join(User, WorkerProfile.user_id == User.id)
        .where(User.name == name)
        .options(
            selectinload(WorkerProfile.user).selectinload(User.locality),
            selectinload(WorkerProfile.skills),
        )
    )
    worker = db.scalar(stmt)
    assert worker is not None
    return worker


def test_haversine_distance_sanity() -> None:
    """Verify Bhatkal local centroid distances are geographically realistic."""
    bhatkal_center = (13.9850, 74.5560)
    shamsuddin_circle = (13.9825, 74.5595)
    murdeshwar = (14.0940, 74.4890)

    near_km = haversine_km(*bhatkal_center, *shamsuddin_circle)
    far_km = haversine_km(*bhatkal_center, *murdeshwar)

    assert 0.1 < near_km < 1.0
    assert 12.0 < far_km < 17.0


def test_eligibility_filtering_and_weighted_ranking(db_session: Session) -> None:
    """Weighted matching should rank Abdul Rahman above closer-but-mismatched Ganesh Naik."""
    job = _get_job_by_title(db_session, "Compound Wall Masonry & Plastering")
    eligible, excluded = rank_workers_for_job(db_session, job)

    eligible_names = [item.worker.user.name for item in eligible]
    excluded_by_name = {
        item.worker.user.name: item.explanation.exclusion_reasons for item in excluded
    }

    assert eligible_names[0] == "Abdul Rahman"
    assert "Ganesh Naik" in eligible_names
    assert eligible[0].explanation.total_score > eligible[1].explanation.total_score
    assert len(eligible[0].explanation.reasons) == 5

    # Imran Khan (Murdeshwar, 6 km radius) and Raju Pujari (busy) must be excluded.
    assert "Imran Khan" in excluded_by_name
    assert any("travel radius" in r for r in excluded_by_name["Imran Khan"])
    assert "Raju Pujari" in excluded_by_name
    assert any("busy" in r for r in excluded_by_name["Raju Pujari"])


def test_date_conflict_excludes_already_booked_worker(db_session: Session) -> None:
    """Bilal Kazia (accepted on 2026-12-15 morning) should be excluded from same-day jobs."""
    job = _get_job_by_title(db_session, "Construction Site Mortar & Material Helper")
    eligible, excluded = rank_workers_for_job(db_session, job)

    eligible_names = [item.worker.user.name for item in eligible]
    excluded_by_name = {
        item.worker.user.name: item.explanation.exclusion_reasons for item in excluded
    }

    assert eligible_names[0] == "Santosh Moger"
    assert "Bilal Kazia" in excluded_by_name
    assert any("Schedule conflict" in r for r in excluded_by_name["Bilal Kazia"])
    assert "Ganesh Naik" in excluded_by_name
    assert any("Not available on Tuesday" in r for r in excluded_by_name["Ganesh Naik"])


def test_worker_job_recommendations_sorted_descending(db_session: Session) -> None:
    """Worker recommendations should return open eligible jobs ranked highest score first."""
    worker = _get_worker_by_name(db_session, "Irfan Mulla")
    eligible, _excluded = rank_jobs_for_worker(db_session, worker)

    assert len(eligible) >= 1
    assert eligible[0].job.title == "Ceiling Fan & Inverter Wiring Check"
    scores = [item.explanation.total_score for item in eligible]
    assert scores == sorted(scores, reverse=True)


def test_evaluation_report_beats_distance_baseline(db_session: Session) -> None:
    """Weighted explainable matching should outperform distance-only baseline across test cases."""
    report = evaluate_matching_vs_baseline(db_session)

    assert report.total_cases == 5
    assert report.engine_top1_accuracy == 1.0
    assert report.engine_top1_accuracy > report.baseline_top1_accuracy
    assert report.engine_mean_precision_at_3 >= report.baseline_mean_precision_at_3
    assert report.exclusion_check_rate == 1.0
