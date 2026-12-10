"""Reference data routes: taxonomy, localities, and demo role-switcher profiles."""

import json
from pathlib import Path

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.api.serializers import serialize_locality, serialize_skill
from app.db.base import get_db
from app.db.models import (
    EmployerProfile,
    Locality,
    Skill,
    User,
    WorkerProfile,
    WorkerSkill,
)
from app.schemas.portal import (
    DemoProfileSummary,
    DemoProfilesResponse,
    LocalityOut,
    SectorOut,
    TaxonomyOut,
)


router = APIRouter(tags=["reference"])
TAXONOMY_PATH = Path(__file__).resolve().parents[2] / "data" / "taxonomy.json"


@router.get("/reference/taxonomy", response_model=TaxonomyOut)
def get_taxonomy(db: Session = Depends(get_db)) -> TaxonomyOut:
    """Return occupation sectors and shared daily-wage skill taxonomy."""
    with TAXONOMY_PATH.open("r", encoding="utf-8") as handle:
        raw_taxonomy = json.load(handle)

    skills = list(db.scalars(select(Skill).order_by(Skill.id)).all())
    return TaxonomyOut(
        sectors=[SectorOut(**sec) for sec in raw_taxonomy.get("sectors", [])],
        skills=[serialize_skill(sk) for sk in skills],
    )


@router.get("/reference/localities", response_model=list[LocalityOut])
def get_localities(db: Session = Depends(get_db)) -> list[LocalityOut]:
    """Return approximate local areas/junctions used for matching."""
    localities = list(db.scalars(select(Locality).order_by(Locality.id)).all())
    return [serialize_locality(loc) for loc in localities]


@router.get("/demo/profiles", response_model=DemoProfilesResponse)
def get_demo_profiles(db: Session = Depends(get_db)) -> DemoProfilesResponse:
    """Return grouped worker and employer profiles for the instant role switcher."""
    workers = list(
        db.scalars(
            select(WorkerProfile)
            .options(
                selectinload(WorkerProfile.user).selectinload(User.locality),
                selectinload(WorkerProfile.skills).selectinload(WorkerSkill.skill),
            )
            .order_by(WorkerProfile.id)
        ).all()
    )
    employers = list(
        db.scalars(
            select(EmployerProfile)
            .options(selectinload(EmployerProfile.user).selectinload(User.locality))
            .order_by(EmployerProfile.id)
        ).all()
    )

    worker_summaries: list[DemoProfileSummary] = []
    for w in workers:
        primary = next((ws.skill.name for ws in w.skills if ws.is_primary), None)
        if primary is None and w.skills:
            primary = w.skills[0].skill.name
        subtitle = f"{primary or 'Worker'} • INR {w.expected_daily_wage}/day • {w.availability_status}"
        worker_summaries.append(
            DemoProfileSummary(
                user_id=w.user_id,
                profile_id=w.id,
                role="worker",
                name=w.user.name,
                subtitle=subtitle,
                locality_name=w.user.locality.name,
            )
        )

    employer_summaries = [
        DemoProfileSummary(
            user_id=e.user_id,
            profile_id=e.id,
            role="employer",
            name=e.user.name,
            subtitle=f"{e.organization_name or e.employer_type.title()} ({e.employer_type})",
            locality_name=e.user.locality.name,
        )
        for e in employers
    ]
    return DemoProfilesResponse(workers=worker_summaries, employers=employer_summaries)
