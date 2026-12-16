"""Intelligence routes: interaction logging, cold-start readiness, and demand forecasting."""

from fastapi import APIRouter, Depends, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.security import get_current_account
from app.db.base import get_db
from app.db.models import Account, UserInteraction
from app.schemas.portal import (
    DemandForecastResponse,
    InteractionCreate,
    InteractionSummaryOut,
)
from app.services.forecasting import compute_demand_forecasts


router = APIRouter(prefix="/intelligence", tags=["intelligence"])
ML_READY_THRESHOLD = 100


@router.post("/interactions", status_code=status.HTTP_201_CREATED)
def log_interaction(
    payload: InteractionCreate,
    account: Account = Depends(get_current_account),
    db: Session = Depends(get_db),
) -> dict[str, str]:
    """Capture marketplace interaction signal (views, clicks, applies, outcomes)."""
    db.add(
        UserInteraction(
            account_id=account.id,
            context=payload.context,
            entity_type=payload.entity_type,
            entity_id=payload.entity_id,
            action=payload.action,
        )
    )
    db.commit()
    return {"status": "recorded"}


@router.get("/summary", response_model=InteractionSummaryOut)
def get_intelligence_summary(db: Session = Depends(get_db)) -> InteractionSummaryOut:
    """Report collected interaction signals and cold-start vs. ML-ready status (Slide 13)."""
    rows = db.execute(
        select(UserInteraction.action, func.count(UserInteraction.id)).group_by(
            UserInteraction.action
        )
    ).all()
    counts = {action: int(cnt) for action, cnt in rows}
    total = sum(counts.values())
    ml_active = total >= ML_READY_THRESHOLD
    note = (
        "Sufficient interaction signals collected; XGBoost reranking pipeline eligible."
        if ml_active
        else (
            f"Cold-start rule-based ranking active ({total}/{ML_READY_THRESHOLD} interaction "
            "signals collected before enabling ML reranking)."
        )
    )
    return InteractionSummaryOut(
        total_interactions=total,
        counts_by_action=counts,
        ml_ready_threshold=ML_READY_THRESHOLD,
        ml_active=ml_active,
        strategy_note=note,
    )


@router.get("/forecast", response_model=DemandForecastResponse)
def get_demand_forecast(
    occupation_key: str | None = None,
    db: Session = Depends(get_db),
) -> DemandForecastResponse:
    """Return separate daily-wage and professional-project demand forecasts (Slide 14)."""
    return compute_demand_forecasts(db, occupation_key=occupation_key)
