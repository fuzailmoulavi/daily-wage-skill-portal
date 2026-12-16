"""Idempotent database initializer and multi-role seeder."""

from datetime import date, timedelta
import json
from pathlib import Path
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import hash_password
from app.db.base import Base, SessionLocal, engine
from app.db.models import (
    Account,
    ClientProfile,
    DemandHistory,
    EmployerProfile,
    Engagement,
    Job,
    JobSkill,
    Locality,
    Notification,
    PortfolioItem,
    ProfessionalProfile,
    Project,
    Review,
    Skill,
    User,
    UserDocument,
    WorkerProfile,
    WorkerSkill,
)


DATA_DIR = Path(__file__).resolve().parents[1] / "data"
DEMO_DEFAULT_PIN = "1234"


def _load_json(filename: str) -> Any:
    """Load a JSON fixture file from app/data."""
    with (DATA_DIR / filename).open("r", encoding="utf-8") as handle:
        return json.load(handle)


def init_db() -> None:
    """Create all database tables if they do not exist."""
    Base.metadata.create_all(bind=engine)


def seed_database(db: Session) -> dict[str, int]:
    """Populate initial taxonomy, localities, 4-role accounts, jobs, projects, and demand history."""
    existing_skill = db.scalar(select(Skill.id).limit(1))
    if existing_skill is not None:
        return {"seeded": 0}

    localities_data = _load_json("localities.json")
    taxonomy_data = _load_json("taxonomy.json")
    seed_data = _load_json("seed_data.json")
    default_pw_hash = hash_password(DEMO_DEFAULT_PIN)

    locality_by_name: dict[str, Locality] = {}
    for loc in localities_data:
        record = Locality(
            name=loc["name"],
            zone=loc["zone"],
            latitude=loc["latitude"],
            longitude=loc["longitude"],
        )
        db.add(record)
        locality_by_name[loc["name"]] = record

    skill_by_slug: dict[str, Skill] = {}
    for sk in taxonomy_data["skills"]:
        record = Skill(
            slug=sk["slug"],
            name=sk["name"],
            short_label=sk["short_label"],
            sector=sk["sector"],
            icon_key=sk["icon_key"],
            description=sk["description"],
            typical_wage_min=sk["typical_wage_min"],
            typical_wage_max=sk["typical_wage_max"],
            related_slugs=sk.get("related_slugs", []),
        )
        db.add(record)
        skill_by_slug[sk["slug"]] = record

    db.flush()

    def _create_user_and_account(item: dict[str, Any], role: str) -> Account:
        user = User(
            full_name=item["name"],
            phone=item["phone"],
            locality_id=locality_by_name[item["locality"]].id,
            preferred_language=item.get("preferred_language", "en"),
        )
        db.add(user)
        db.flush()

        account = Account(
            user_id=user.id,
            role=role,
            login_identifier=item["login_identifier"],
            password_hash=default_pw_hash,
            is_verified=item.get("is_verified", False),
        )
        db.add(account)
        db.flush()

        for doc in item.get("documents", []):
            db.add(
                UserDocument(
                    account_id=account.id,
                    doc_type=doc["doc_type"],
                    title=doc["title"],
                    reference_number=doc["reference_number"],
                    verified_status=doc.get("verified_status", "pending"),
                )
            )
        return account

    workers_by_key: dict[str, WorkerProfile] = {}
    for w in seed_data["workers"]:
        acc = _create_user_and_account(w, "worker")
        profile = WorkerProfile(
            account_id=acc.id,
            experience_years=w["experience_years"],
            expected_daily_wage=w["expected_daily_wage"],
            wage_negotiable=w.get("wage_negotiable", True),
            travel_radius_km=w["travel_radius_km"],
            availability_status=w.get("availability_status", "available"),
            shift_preference=w.get("shift_preference", "full_day"),
            available_weekdays=w.get("available_weekdays", []),
            completed_jobs_count=w.get("completed_jobs_count", 0),
            avg_rating=w.get("avg_rating"),
            bio_note=w.get("bio_note"),
        )
        db.add(profile)
        db.flush()

        for sk in w["skills"]:
            db.add(
                WorkerSkill(
                    worker_id=profile.id,
                    skill_id=skill_by_slug[sk["slug"]].id,
                    is_primary=sk.get("is_primary", False),
                    years_in_skill=sk.get("years_in_skill", 0.0),
                )
            )
        workers_by_key[w["key"]] = profile

    employers_by_key: dict[str, EmployerProfile] = {}
    for e in seed_data["employers"]:
        acc = _create_user_and_account(e, "employer")
        employer = EmployerProfile(
            account_id=acc.id,
            employer_type=e["employer_type"],
            organization_name=e.get("organization_name"),
            avg_rating=e.get("avg_rating"),
            total_jobs_posted=0,
        )
        db.add(employer)
        employers_by_key[e["key"]] = employer

    clients_by_key: dict[str, ClientProfile] = {}
    for c in seed_data.get("clients", []):
        acc = _create_user_and_account(c, "client")
        client = ClientProfile(
            account_id=acc.id,
            client_type=c["client_type"],
            organization_name=c.get("organization_name"),
            avg_rating=c.get("avg_rating"),
            total_projects_posted=0,
        )
        db.add(client)
        clients_by_key[c["key"]] = client

    professionals_by_key: dict[str, ProfessionalProfile] = {}
    for p in seed_data.get("professionals", []):
        acc = _create_user_and_account(p, "professional")
        prof = ProfessionalProfile(
            account_id=acc.id,
            specialization=p["specialization"],
            secondary_specializations=p.get("secondary_specializations", []),
            qualifications=p.get("qualifications", []),
            licenses=p.get("licenses", []),
            experience_years=p["experience_years"],
            expected_fee=p["expected_fee"],
            fee_unit=p.get("fee_unit", "per_project"),
            travel_radius_km=p.get("travel_radius_km", 25.0),
            availability_status=p.get("availability_status", "available"),
            completed_projects_count=p.get("completed_projects_count", 0),
            avg_rating=p.get("avg_rating"),
            bio_note=p.get("bio_note"),
        )
        db.add(prof)
        db.flush()
        for item in p.get("portfolio", []):
            db.add(
                PortfolioItem(
                    professional_id=prof.id,
                    title=item["title"],
                    category=item["category"],
                    location_name=item["location_name"],
                    completion_year=item["completion_year"],
                    project_value_inr=item.get("project_value_inr"),
                    summary=item["summary"],
                )
            )
        professionals_by_key[p["key"]] = prof

    db.flush()

    jobs_by_key: dict[str, Job] = {}
    for j in seed_data["jobs"]:
        employer = employers_by_key[j["employer_key"]]
        employer.total_jobs_posted += 1
        job = Job(
            employer_id=employer.id,
            title=j["title"],
            sector=j["sector"],
            description=j.get("description"),
            daily_wage=j["daily_wage"],
            wage_negotiable=j.get("wage_negotiable", False),
            work_date=date.fromisoformat(j["work_date"]),
            duration_days=j.get("duration_days", 1),
            shift=j.get("shift", "full_day"),
            start_time=j.get("start_time", "08:00"),
            hours_per_day=j.get("hours_per_day", 8.0),
            workers_needed=j.get("workers_needed", 1),
            locality_id=locality_by_name[j["locality"]].id,
            status=j.get("status", "open"),
        )
        db.add(job)
        db.flush()
        for sk in j["skills"]:
            db.add(
                JobSkill(
                    job_id=job.id,
                    skill_id=skill_by_slug[sk["slug"]].id,
                    is_mandatory=sk.get("is_mandatory", True),
                )
            )
        jobs_by_key[j["key"]] = job

    projects_by_key: dict[str, Project] = {}
    for pr in seed_data.get("projects", []):
        client = clients_by_key[pr["client_key"]]
        client.total_projects_posted += 1
        project = Project(
            client_id=client.id,
            title=pr["title"],
            specialization=pr["specialization"],
            scope_summary=pr["scope_summary"],
            budget_min=pr["budget_min"],
            budget_max=pr["budget_max"],
            start_date=date.fromisoformat(pr["start_date"]),
            duration_weeks=pr.get("duration_weeks", 4),
            locality_id=locality_by_name[pr["locality"]].id,
            required_qualifications=pr.get("required_qualifications", []),
            required_licenses=pr.get("required_licenses", []),
            preferred_specializations=pr.get("preferred_specializations", []),
            status=pr.get("status", "open"),
        )
        db.add(project)
        projects_by_key[pr["key"]] = project

    db.flush()

    for eng in seed_data["engagements"]:
        opp_type = eng.get("opportunity_type", "job")
        if opp_type == "job":
            job = jobs_by_key[eng["job_key"]]
            worker = workers_by_key[eng["worker_key"]]
            engagement = Engagement(
                opportunity_type="job",
                job_id=job.id,
                worker_id=worker.id,
                initiated_by=eng["initiated_by"],
                status=eng["status"],
                proposed_amount=eng.get("proposed_amount"),
                contact_shared=eng.get("contact_shared", False),
                message=eng.get("message"),
            )
            db.add(engagement)
            db.flush()

            if eng["initiated_by"] == "employer" and eng["status"] == "pending":
                db.add(
                    Notification(
                        account_id=worker.account_id,
                        type="invitation_received",
                        title=f"New Job Invite: {job.title}",
                        message=eng.get("message") or f"Invited for {job.title}.",
                        related_entity_type="job",
                        related_entity_id=job.id,
                        related_engagement_id=engagement.id,
                    )
                )
            elif eng["status"] == "accepted":
                db.add(
                    Notification(
                        account_id=worker.account_id,
                        type="status_changed",
                        title=f"Booking Confirmed: {job.title}",
                        message="Your application was accepted. Contact details unlocked.",
                        related_entity_type="job",
                        related_entity_id=job.id,
                        related_engagement_id=engagement.id,
                    )
                )
            elif eng["status"] == "completed":
                if eng.get("worker_rating"):
                    db.add(
                        Review(
                            engagement_id=engagement.id,
                            reviewer_account_id=job.employer.account_id,
                            reviewee_account_id=worker.account_id,
                            rating=eng["worker_rating"],
                            comment="Completed daily work cleanly and on schedule.",
                        )
                    )
                if eng.get("employer_rating"):
                    db.add(
                        Review(
                            engagement_id=engagement.id,
                            reviewer_account_id=worker.account_id,
                            reviewee_account_id=job.employer.account_id,
                            rating=eng["employer_rating"],
                            comment="Fair pay and prompt settlement.",
                        )
                    )
        else:
            project = projects_by_key[eng["project_key"]]
            prof = professionals_by_key[eng["professional_key"]]
            engagement = Engagement(
                opportunity_type="project",
                project_id=project.id,
                professional_id=prof.id,
                initiated_by=eng["initiated_by"],
                status=eng["status"],
                proposed_amount=eng.get("proposed_amount"),
                contact_shared=eng.get("contact_shared", False),
                message=eng.get("message"),
            )
            db.add(engagement)
            db.flush()
            if eng["status"] == "completed" and eng.get("worker_rating"):
                db.add(
                    Review(
                        engagement_id=engagement.id,
                        reviewer_account_id=project.client.account_id,
                        reviewee_account_id=prof.account_id,
                        rating=eng["worker_rating"],
                        comment="Delivered clear architectural & lighting drawings on budget.",
                    )
                )

    start_monday = date(2026, 10, 12)
    demand_rows = 0
    for series in seed_data.get("demand_history", []):
        loc_id = locality_by_name[series["locality"]].id
        for idx, count in enumerate(series["weeks"]):
            wk_date = start_monday + timedelta(days=7 * idx)
            db.add(
                DemandHistory(
                    series_type=series["series_type"],
                    occupation_key=series["occupation_key"],
                    occupation_label=series["occupation_label"],
                    locality_id=loc_id,
                    week_start=wk_date,
                    postings_count=count,
                    applications_count=int(round(count * 1.8)),
                    completions_count=max(1, int(round(count * 0.85))),
                )
            )
            demand_rows += 1

    db.commit()
    return {
        "seeded": 1,
        "localities": len(locality_by_name),
        "skills": len(skill_by_slug),
        "workers": len(workers_by_key),
        "employers": len(employers_by_key),
        "clients": len(clients_by_key),
        "professionals": len(professionals_by_key),
        "jobs": len(jobs_by_key),
        "projects": len(projects_by_key),
        "demand_rows": demand_rows,
    }


def ensure_seeded() -> dict[str, int]:
    """Initialize tables and seed initial fixtures when the database is empty."""
    init_db()
    with SessionLocal() as db:
        return seed_database(db)


if __name__ == "__main__":
    summary = ensure_seeded()
    print(f"Database initialization summary: {summary}")
