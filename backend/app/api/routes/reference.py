"""Reference data routes: full taxonomy, localities, and 4-role demo accounts."""

import json
from pathlib import Path

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.api.serializers import serialize_locality, serialize_skill
from app.db.base import get_db
from app.db.models import (
    Account,
    ClientProfile,
    EmployerProfile,
    Locality,
    ProfessionalProfile,
    Skill,
    User,
    WorkerProfile,
    WorkerSkill,
)
from app.schemas.portal import (
    DemoAccountSummary,
    DemoProfilesResponse,
    LocalityOut,
    SectorOut,
    SpecializationOut,
    TaxonomyOut,
)


router = APIRouter(tags=["reference"])
TAXONOMY_PATH = Path(__file__).resolve().parents[2] / "data" / "taxonomy.json"


@router.get("/reference/taxonomy", response_model=TaxonomyOut)
def get_taxonomy(db: Session = Depends(get_db)) -> TaxonomyOut:
    """Return daily-wage sectors/skills and professional specializations/credentials."""
    with TAXONOMY_PATH.open("r", encoding="utf-8") as handle:
        raw = json.load(handle)

    skills = list(db.scalars(select(Skill).order_by(Skill.id)).all())
    return TaxonomyOut(
        sectors=[SectorOut(**sec) for sec in raw.get("sectors", [])],
        skills=[serialize_skill(sk) for sk in skills],
        professional_specializations=[
            SpecializationOut(**sp) for sp in raw.get("professional_specializations", [])
        ],
        standard_qualifications=list(raw.get("standard_qualifications", [])),
        standard_licenses=list(raw.get("standard_licenses", [])),
    )


@router.get("/reference/localities", response_model=list[LocalityOut])
def get_localities(db: Session = Depends(get_db)) -> list[LocalityOut]:
    """Return approximate local areas/junctions used for matching."""
    localities = list(db.scalars(select(Locality).order_by(Locality.id)).all())
    return [serialize_locality(loc) for loc in localities]


@router.get("/demo/profiles", response_model=DemoProfilesResponse)
def get_demo_profiles(db: Session = Depends(get_db)) -> DemoProfilesResponse:
    """Return grouped demo accounts across all 4 marketplace roles."""
    workers = list(
        db.scalars(
            select(WorkerProfile)
            .options(
                selectinload(WorkerProfile.account)
                .selectinload(Account.user)
                .selectinload(User.locality),
                selectinload(WorkerProfile.skills).selectinload(WorkerSkill.skill),
            )
            .order_by(WorkerProfile.id)
        ).all()
    )
    employers = list(
        db.scalars(
            select(EmployerProfile)
            .options(
                selectinload(EmployerProfile.account)
                .selectinload(Account.user)
                .selectinload(User.locality)
            )
            .order_by(EmployerProfile.id)
        ).all()
    )
    clients = list(
        db.scalars(
            select(ClientProfile)
            .options(
                selectinload(ClientProfile.account)
                .selectinload(Account.user)
                .selectinload(User.locality)
            )
            .order_by(ClientProfile.id)
        ).all()
    )
    professionals = list(
        db.scalars(
            select(ProfessionalProfile)
            .options(
                selectinload(ProfessionalProfile.account)
                .selectinload(Account.user)
                .selectinload(User.locality)
            )
            .order_by(ProfessionalProfile.id)
        ).all()
    )

    worker_summaries: list[DemoAccountSummary] = []
    for w in workers:
        primary = next((ws.skill.name for ws in w.skills if ws.is_primary), None)
        if primary is None and w.skills:
            primary = w.skills[0].skill.name
        worker_summaries.append(
            DemoAccountSummary(
                account_id=w.account_id,
                user_id=w.account.user_id,
                profile_id=w.id,
                role="worker",
                login_identifier=w.account.login_identifier,
                name=w.account.user.full_name,
                subtitle=f"{primary or 'Worker'} • INR {w.expected_daily_wage}/day • {w.availability_status}",
                locality_name=w.account.user.locality.name,
            )
        )

    employer_summaries = [
        DemoAccountSummary(
            account_id=e.account_id,
            user_id=e.account.user_id,
            profile_id=e.id,
            role="employer",
            login_identifier=e.account.login_identifier,
            name=e.account.user.full_name,
            subtitle=f"{e.organization_name or e.employer_type.title()} ({e.employer_type})",
            locality_name=e.account.user.locality.name,
        )
        for e in employers
    ]

    client_summaries = [
        DemoAccountSummary(
            account_id=c.account_id,
            user_id=c.account.user_id,
            profile_id=c.id,
            role="client",
            login_identifier=c.account.login_identifier,
            name=c.account.user.full_name,
            subtitle=f"{c.organization_name or c.client_type.title()} ({c.client_type})",
            locality_name=c.account.user.locality.name,
        )
        for c in clients
    ]

    prof_summaries = [
        DemoAccountSummary(
            account_id=p.account_id,
            user_id=p.account.user_id,
            profile_id=p.id,
            role="professional",
            login_identifier=p.account.login_identifier,
            name=p.account.user.full_name,
            subtitle=f"{p.specialization.replace('_', ' ').title()} • INR {p.expected_fee:,}",
            locality_name=p.account.user.locality.name,
        )
        for p in professionals
    ]

    return DemoProfilesResponse(
        workers=worker_summaries,
        employers=employer_summaries,
        clients=client_summaries,
        professionals=prof_summaries,
    )
