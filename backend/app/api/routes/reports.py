"""Safety and dispute reporting routes."""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.serializers import serialize_report
from app.db.base import get_db
from app.db.models import Job, Report, User
from app.schemas.portal import ReportCreate, ReportOut


router = APIRouter(tags=["reports"])


@router.get("/reports", response_model=list[ReportOut])
def list_reports(db: Session = Depends(get_db)) -> list[ReportOut]:
    """List submitted safety/dispute reports newest first."""
    reports = list(
        db.scalars(select(Report).order_by(Report.created_at.desc(), Report.id.desc())).all()
    )
    return [serialize_report(r) for r in reports]


@router.post("/reports", response_model=ReportOut, status_code=status.HTTP_201_CREATED)
def create_report(payload: ReportCreate, db: Session = Depends(get_db)) -> ReportOut:
    """Submit a safety or wage-dispute report against a job listing or user."""
    if db.get(User, payload.reporter_user_id) is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Reporter user {payload.reporter_user_id} not found",
        )
    target_model = Job if payload.target_type == "job" else User
    if db.get(target_model, payload.target_id) is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Target {payload.target_type} {payload.target_id} not found",
        )

    report = Report(
        reporter_user_id=payload.reporter_user_id,
        target_type=payload.target_type,
        target_id=payload.target_id,
        reason=payload.reason.strip(),
        details=payload.details,
        status="open",
    )
    db.add(report)
    db.commit()
    db.refresh(report)
    return serialize_report(report)
