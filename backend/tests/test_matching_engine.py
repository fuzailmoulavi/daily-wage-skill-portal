"""Unit and scenario tests for Daily-Wage and Professional Project matching engines."""

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.db.models import (
    Account,
    ClientProfile,
    EmployerProfile,
    Job,
    JobSkill,
    ProfessionalProfile,
    Project,
    User,
    WorkerProfile,
)
from app.services.forecasting import compute_demand_forecasts
from app.services.matching import (
    evaluate_matching_vs_baseline,
    haversine_km,
    rank_jobs_for_worker,
    rank_professionals_for_project,
    rank_workers_for_job,
)


def _get_job_by_title(db: Session, title: str) -> Job:
    stmt = (
        select(Job)
        .where(Job.title == title)
        .options(
            selectinload(Job.employer)
            .selectinload(EmployerProfile.account)
            .selectinload(Account.user),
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
        .join(Account, WorkerProfile.account_id == Account.id)
        .join(User, Account.user_id == User.id)
        .where(User.full_name == name)
        .options(
            selectinload(WorkerProfile.account)
            .selectinload(Account.user)
            .selectinload(User.locality),
            selectinload(WorkerProfile.skills),
        )
    )
    worker = db.scalar(stmt)
    assert worker is not None
    return worker


def _get_project_by_title(db: Session, title: str) -> Project:
    stmt = (
        select(Project)
        .where(Project.title == title)
        .options(
            selectinload(Project.client)
            .selectinload(ClientProfile.account)
            .selectinload(Account.user),
            selectinload(Project.locality),
            selectinload(Project.engagements),
        )
    )
    proj = db.scalar(stmt)
    assert proj is not None
    return proj


def test_haversine_distance_sanity() -> None:
    near_km = haversine_km(13.9850, 74.5560, 13.9825, 74.5595)
    far_km = haversine_km(13.9850, 74.5560, 14.0940, 74.4890)
    assert 0.1 < near_km < 1.0
    assert 12.0 < far_km < 17.0


def test_daily_wage_eligibility_and_slide10_ranking(db_session: Session) -> None:
    """Weighted matching (0.35S+0.20D+0.20W+0.15E+0.10A) ranks Abdul Rahman #1."""
    job = _get_job_by_title(db_session, "Compound Wall Masonry & Plastering")
    eligible, excluded = rank_workers_for_job(db_session, job)

    eligible_names = [item.worker.account.user.full_name for item in eligible]
    excluded_by_name = {
        item.worker.account.user.full_name: item.explanation.exclusion_reasons
        for item in excluded
    }

    assert eligible_names[0] == "Abdul Rahman"
    assert eligible[0].explanation.total_score > eligible[1].explanation.total_score
    assert set(eligible[0].explanation.breakdown.keys()) == {
        "skill",
        "distance",
        "wage",
        "experience",
        "availability",
    }
    assert "Imran Khan" in excluded_by_name
    assert "Raju Pujari" in excluded_by_name


def test_date_conflict_excludes_already_booked_worker(db_session: Session) -> None:
    job = _get_job_by_title(db_session, "Construction Site Mortar & Material Helper")
    eligible, excluded = rank_workers_for_job(db_session, job)

    eligible_names = [item.worker.account.user.full_name for item in eligible]
    excluded_by_name = {
        item.worker.account.user.full_name: item.explanation.exclusion_reasons
        for item in excluded
    }

    assert eligible_names[0] == "Santosh Moger"
    assert "Bilal Kazia" in excluded_by_name
    assert any("Schedule conflict" in r for r in excluded_by_name["Bilal Kazia"])
    assert "Ganesh Naik" in excluded_by_name


def test_professional_project_mandatory_credentials_filter(db_session: Session) -> None:
    """Unlicensed professionals must fail mandatory license & qualification checks."""
    project = _get_project_by_title(
        db_session, "3BHK Coastal Villa Architecture & Municipal Plans"
    )
    eligible, excluded = rank_professionals_for_project(db_session, project)

    eligible_names = [item.professional.account.user.full_name for item in eligible]
    excluded_by_name = {
        item.professional.account.user.full_name: item.explanation.exclusion_reasons
        for item in excluded
    }

    assert eligible_names[0] == "Ar. Ayesha Kazia"
    assert "Naveed Design Studio" in excluded_by_name
    assert any("Missing mandatory" in r for r in excluded_by_name["Naveed Design Studio"])
    assert len(eligible[0].explanation.breakdown) == 7


def test_worker_job_recommendations_sorted_descending(db_session: Session) -> None:
    worker = _get_worker_by_name(db_session, "Irfan Mulla")
    eligible, _ = rank_jobs_for_worker(db_session, worker)
    assert len(eligible) >= 1
    assert eligible[0].job.title == "Ceiling Fan & Inverter Wiring Check"
    scores = [item.explanation.total_score for item in eligible]
    assert scores == sorted(scores, reverse=True)


def test_dual_evaluation_report_and_demand_forecasting(db_session: Session) -> None:
    """Both daily-wage & professional evaluation and separate forecast series succeed."""
    report = evaluate_matching_vs_baseline(db_session)
    assert report.total_cases == 8
    assert report.engine_top1_accuracy == 1.0
    assert report.engine_top1_accuracy > report.baseline_top1_accuracy
    assert report.engine_mean_ndcg_at_3 >= report.baseline_mean_ndcg_at_3
    assert report.exclusion_check_rate == 1.0

    forecast = compute_demand_forecasts(db_session)
    assert len(forecast.daily_wage_series) == 4
    assert len(forecast.professional_series) == 3
    first_series = forecast.daily_wage_series[0]
    forecast_pts = [pt for pt in first_series.points if pt.is_forecast]
    assert len(forecast_pts) == 4
    assert all(pt.upper_bound >= pt.lower_bound for pt in forecast_pts)
