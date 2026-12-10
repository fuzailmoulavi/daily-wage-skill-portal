"""Idempotent database initializer and seeder for taxonomy, localities, and sample data."""

from datetime import date
import json
from pathlib import Path
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.base import Base, SessionLocal, engine
from app.db.models import (
    EmployerProfile,
    Engagement,
    Job,
    JobSkill,
    Locality,
    Notification,
    Skill,
    User,
    WorkerProfile,
    WorkerSkill,
)


DATA_DIR = Path(__file__).resolve().parents[1] / "data"


def _load_json(filename: str) -> Any:
    """Load a JSON fixture file from app/data."""
    with (DATA_DIR / filename).open("r", encoding="utf-8") as handle:
        return json.load(handle)


def init_db() -> None:
    """Create all database tables if they do not exist."""
    Base.metadata.create_all(bind=engine)


def seed_database(db: Session) -> dict[str, int]:
    """Populate initial taxonomy, localities, profiles, jobs, and engagements once."""
    existing_skill = db.scalar(select(Skill.id).limit(1))
    if existing_skill is not None:
        return {"seeded": 0}

    localities_data = _load_json("localities.json")
    taxonomy_data = _load_json("taxonomy.json")
    seed_data = _load_json("seed_data.json")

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

    workers_by_key: dict[str, WorkerProfile] = {}
    for w in seed_data["workers"]:
        user = User(
            name=w["name"],
            role="worker",
            phone=w["phone"],
            locality_id=locality_by_name[w["locality"]].id,
            preferred_language=w.get("preferred_language", "en"),
            is_verified=w.get("is_verified", False),
        )
        db.add(user)
        db.flush()

        profile = WorkerProfile(
            user_id=user.id,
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
        user = User(
            name=e["name"],
            role="employer",
            phone=e["phone"],
            locality_id=locality_by_name[e["locality"]].id,
            preferred_language=e.get("preferred_language", "en"),
            is_verified=e.get("is_verified", False),
        )
        db.add(user)
        db.flush()

        employer = EmployerProfile(
            user_id=user.id,
            employer_type=e["employer_type"],
            organization_name=e.get("organization_name"),
            avg_rating=e.get("avg_rating"),
            total_jobs_posted=0,
        )
        db.add(employer)
        employers_by_key[e["key"]] = employer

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

    db.flush()

    for eng in seed_data["engagements"]:
        job = jobs_by_key[eng["job_key"]]
        worker = workers_by_key[eng["worker_key"]]
        engagement = Engagement(
            job_id=job.id,
            worker_id=worker.id,
            initiated_by=eng["initiated_by"],
            status=eng["status"],
            proposed_wage=eng.get("proposed_wage"),
            contact_shared=eng.get("contact_shared", False),
            message=eng.get("message"),
            worker_rating=eng.get("worker_rating"),
            employer_rating=eng.get("employer_rating"),
        )
        db.add(engagement)
        db.flush()

        if eng["initiated_by"] == "employer" and eng["status"] == "pending":
            db.add(
                Notification(
                    user_id=worker.user_id,
                    type="invitation_received",
                    title=f"New Job Invite: {job.title}",
                    message=eng.get("message") or f"Invited for {job.title} at INR {job.daily_wage}/day.",
                    related_job_id=job.id,
                    related_engagement_id=engagement.id,
                )
            )
        elif eng["status"] == "accepted":
            db.add(
                Notification(
                    user_id=worker.user_id,
                    type="status_changed",
                    title=f"Booking Confirmed: {job.title}",
                    message="Your application was accepted. Contact details are now unlocked.",
                    related_job_id=job.id,
                    related_engagement_id=engagement.id,
                )
            )

    db.commit()
    return {
        "seeded": 1,
        "localities": len(locality_by_name),
        "skills": len(skill_by_slug),
        "workers": len(workers_by_key),
        "employers": len(employers_by_key),
        "jobs": len(jobs_by_key),
    }


def ensure_seeded() -> dict[str, int]:
    """Initialize tables and seed initial fixtures when the database is empty."""
    init_db()
    with SessionLocal() as db:
        return seed_database(db)


if __name__ == "__main__":
    summary = ensure_seeded()
    print(f"Database initialization summary: {summary}")
