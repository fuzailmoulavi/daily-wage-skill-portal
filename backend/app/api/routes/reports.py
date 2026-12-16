"""Safety and dispute reporting routes with RBAC and audit logging."""

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.serializers import serialize_report
from app.core.security import enforce_rate_limit, get_current_account, record_audit
from app.db.base import get_db
from app.db.models import Account, Job, Project, Report
from app.schemas.portal import ReportCreate, ReportOut


router = APIRouter(tags=["reports"])


@router.get("/reports", response_model=list[ReportOut])
def list_my_reports(
    account: Account = Depends(get_current_account),
    db: Session = Depends(get_db),
) -> list[ReportOut]:
    """List safety reports filed by the authenticated account."""
    reports = list(
        db.scalars(
            select(Report)
            .where(Report.reporter_account_id == account.id)
            .order_by(Report.created_at.desc(), Report.id.desc())
        ).all()
    )
    return [serialize_report(r) for r in reports]


@router.post("/reports", response_model=ReportOut, status_code=status.HTTP_201_CREATED)
def create_report(
    payload: ReportCreate,
    request: Request,
    account: Account = Depends(get_current_account),
    db: Session = Depends(get_db),
) -> ReportOut:
    """File a safety or dispute report tied to the authenticated reporter account."""
    enforce_rate_limit(request, "create_report")
    target_model = (
        Job
        if payload.target_type == "job"
        else Project
        if payload.target_type == "project"
        else Account
    )
    if db.get(target_model, payload.target_id) is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Target {payload.target_type} {payload.target_id} not found",
        )

    report = Report(
        reporter_account_id=account.id,
        target_type=payload.target_type,
        target_id=payload.target_id,
        reason=payload.reason.strip(),
        details=payload.details,
        status="open",
    )
    db.add(report)
    record_audit(
        db,
        account_id=account.id,
        action="report_submitted",
        resource_type=payload.target_type,
        resource_id=payload.target_id,
        detail=payload.reason.strip(),
    )
    db.commit()
    db.refresh(report)
    return serialize_report(report)
