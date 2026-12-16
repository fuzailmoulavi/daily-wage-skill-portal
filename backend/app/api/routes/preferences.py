"""Account- and context-scoped personalized matching preferences (Slide 12)."""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import get_current_account, record_audit
from app.db.base import get_db
from app.db.models import Account, MatchingPreference
from app.schemas.portal import (
    MatchingContextType,
    MatchingPreferenceOut,
    MatchingPreferenceUpdate,
)
from app.services.matching import (
    default_daily_wage_weights_dict,
    default_professional_weights_dict,
    normalize_weight_dict,
)


router = APIRouter(prefix="/preferences", tags=["personalization"])


def _defaults_for_context(context: MatchingContextType) -> dict[str, float]:
    return (
        default_daily_wage_weights_dict()
        if context == "daily_wage"
        else default_professional_weights_dict()
    )


def get_effective_preferences(
    db: Session,
    account_id: int,
    context: MatchingContextType,
) -> tuple[dict[str, float], dict]:
    """Load saved weights + hard filters for (account_id, context), or defaults."""
    defaults = _defaults_for_context(context)
    pref = db.scalar(
        select(MatchingPreference).where(
            MatchingPreference.account_id == account_id,
            MatchingPreference.context == context,
        )
    )
    if pref is None:
        return defaults, {}
    return normalize_weight_dict(pref.weights or {}, defaults), dict(
        pref.hard_filters or {}
    )


@router.get("/{context}", response_model=MatchingPreferenceOut)
def read_preferences(
    context: MatchingContextType,
    account: Account = Depends(get_current_account),
    db: Session = Depends(get_db),
) -> MatchingPreferenceOut:
    """Read account-scoped matching priorities and hard constraints."""
    defaults = _defaults_for_context(context)
    pref = db.scalar(
        select(MatchingPreference).where(
            MatchingPreference.account_id == account.id,
            MatchingPreference.context == context,
        )
    )
    if pref is None:
        return MatchingPreferenceOut(
            context=context,
            is_custom=False,
            weights=defaults,
            default_weights=defaults,
            hard_filters={},
        )
    return MatchingPreferenceOut(
        context=context,
        is_custom=True,
        weights=normalize_weight_dict(pref.weights or {}, defaults),
        default_weights=defaults,
        hard_filters=dict(pref.hard_filters or {}),
    )


@router.put("/{context}", response_model=MatchingPreferenceOut)
def save_preferences(
    context: MatchingContextType,
    payload: MatchingPreferenceUpdate,
    account: Account = Depends(get_current_account),
    db: Session = Depends(get_db),
) -> MatchingPreferenceOut:
    """Save personalized weights (normalized to 1.0) and independent hard constraints."""
    defaults = _defaults_for_context(context)
    unknown_keys = set(payload.weights.keys()) - set(defaults.keys())
    if unknown_keys:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Unsupported weight key(s) for '{context}': {sorted(unknown_keys)}",
        )
    normalized = normalize_weight_dict(payload.weights, defaults)

    pref = db.scalar(
        select(MatchingPreference).where(
            MatchingPreference.account_id == account.id,
            MatchingPreference.context == context,
        )
    )
    if pref is None:
        pref = MatchingPreference(
            account_id=account.id,
            context=context,
            weights=normalized,
            hard_filters=payload.hard_filters,
        )
        db.add(pref)
    else:
        pref.weights = normalized
        pref.hard_filters = payload.hard_filters

    record_audit(
        db,
        account_id=account.id,
        action="preferences_updated",
        resource_type="matching_preference",
        detail=f"Updated {context} matching preferences",
    )
    db.commit()
    return MatchingPreferenceOut(
        context=context,
        is_custom=True,
        weights=normalized,
        default_weights=defaults,
        hard_filters=dict(pref.hard_filters or {}),
    )


@router.delete("/{context}", response_model=MatchingPreferenceOut)
def reset_preferences(
    context: MatchingContextType,
    account: Account = Depends(get_current_account),
    db: Session = Depends(get_db),
) -> MatchingPreferenceOut:
    """Reset personalized preferences back to default weights for this account & context."""
    pref = db.scalar(
        select(MatchingPreference).where(
            MatchingPreference.account_id == account.id,
            MatchingPreference.context == context,
        )
    )
    if pref is not None:
        db.delete(pref)
        record_audit(
            db,
            account_id=account.id,
            action="preferences_reset",
            resource_type="matching_preference",
            detail=f"Reset {context} preferences to defaults",
        )
        db.commit()
    defaults = _defaults_for_context(context)
    return MatchingPreferenceOut(
        context=context,
        is_custom=False,
        weights=defaults,
        default_weights=defaults,
        hard_filters={},
    )
