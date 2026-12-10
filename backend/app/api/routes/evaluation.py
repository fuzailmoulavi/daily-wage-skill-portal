"""Evaluation endpoint comparing weighted explainable matching vs. distance baseline."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.db.base import get_db
from app.schemas.portal import EvaluationReportResponse
from app.services.matching import evaluate_matching_vs_baseline


router = APIRouter(tags=["evaluation"])


@router.get("/evaluation/compare", response_model=EvaluationReportResponse)
def compare_matching_vs_baseline(
    db: Session = Depends(get_db),
) -> EvaluationReportResponse:
    """Evaluate weighted ranking against simple skill-and-distance sorting."""
    return evaluate_matching_vs_baseline(db)
