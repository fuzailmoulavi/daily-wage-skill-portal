"""Separate-series job-demand forecasting (Moving Average + Exponential Smoothing + uncertainty)."""

from collections import defaultdict
from datetime import timedelta
from math import sqrt

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.db.models import DemandHistory
from app.schemas.portal import (
    DemandForecastResponse,
    DemandForecastSeriesOut,
    ForecastPointOut,
)


def _forecast_series_group(
    rows: list[DemandHistory],
    alpha: float = 0.45,
    beta: float = 0.25,
    horizon_weeks: int = 4,
) -> DemandForecastSeriesOut:
    """Compute 4-week moving average, Holt exponential smoothing, backtest MAE, and forecast bounds."""
    ordered = sorted(rows, key=lambda r: r.week_start)
    actuals = [float(r.postings_count) for r in ordered]
    n = len(actuals)

    # Exponential smoothing with trend (Holt's linear method)
    level = actuals[0]
    trend = (actuals[1] - actuals[0]) if n > 1 else 0.0
    backtest_errors: list[float] = []
    points: list[ForecastPointOut] = []

    for idx, row in enumerate(ordered):
        ma_window = actuals[max(0, idx - 3) : idx + 1]
        ma_val = round(sum(ma_window) / len(ma_window), 2)

        if idx == 0:
            one_step_pred = actuals[0]
        else:
            one_step_pred = max(0.0, level + trend)
            if idx >= max(2, n - 4):
                backtest_errors.append(abs(actuals[idx] - one_step_pred))
            prev_level = level
            level = alpha * actuals[idx] + (1.0 - alpha) * (level + trend)
            trend = beta * (level - prev_level) + (1.0 - beta) * trend

        points.append(
            ForecastPointOut(
                week_start=row.week_start,
                actual=row.postings_count,
                moving_avg=ma_val,
                exp_smoothing=round(one_step_pred, 2),
                lower_bound=None,
                upper_bound=None,
                is_forecast=False,
            )
        )

    mae = (
        round(sum(backtest_errors) / len(backtest_errors), 2)
        if backtest_errors
        else 1.0
    )
    rmse = (
        sqrt(sum(err * err for err in backtest_errors) / len(backtest_errors))
        if backtest_errors
        else 1.0
    )
    sigma = max(rmse, 0.8)

    last_date = ordered[-1].week_start
    next_week_est = max(0.0, level + trend)
    first_bounds = (
        max(0.0, round(next_week_est - 1.28 * sigma, 1)),
        round(next_week_est + 1.28 * sigma, 1),
    )

    for step in range(1, horizon_weeks + 1):
        proj_date = last_date + timedelta(days=7 * step)
        pred = max(0.0, level + step * trend)
        spread = 1.28 * sigma * sqrt(step)
        lo = max(0.0, round(pred - spread, 1))
        hi = round(pred + spread, 1)
        ma_recent = round(sum(actuals[-4:]) / min(4, len(actuals)), 2)
        points.append(
            ForecastPointOut(
                week_start=proj_date,
                actual=None,
                moving_avg=ma_recent,
                exp_smoothing=round(pred, 2),
                lower_bound=lo,
                upper_bound=hi,
                is_forecast=True,
            )
        )

    if trend > 0.2:
        trend_label = "rising"
    elif trend < -0.2:
        trend_label = "cooling"
    else:
        trend_label = "stable"

    head = ordered[0]
    return DemandForecastSeriesOut(
        series_type=head.series_type,
        occupation_key=head.occupation_key,
        occupation_label=head.occupation_label,
        locality_name=head.locality.name,
        trend=trend_label,
        latest_weekly_postings=ordered[-1].postings_count,
        next_week_estimate=round(next_week_est, 1),
        uncertainty_range=f"{first_bounds[0]:.1f}–{first_bounds[1]:.1f} jobs/wk",
        backtest_mae=mae,
        points=points,
    )


def compute_demand_forecasts(
    db: Session,
    occupation_key: str | None = None,
) -> DemandForecastResponse:
    """Compute separate Moving Average & Exponential Smoothing forecasts by market track."""
    stmt = (
        select(DemandHistory)
        .options(selectinload(DemandHistory.locality))
        .order_by(DemandHistory.week_start.asc())
    )
    rows = list(db.scalars(stmt).all())

    grouped: dict[tuple[str, str, int], list[DemandHistory]] = defaultdict(list)
    for row in rows:
        if occupation_key and row.occupation_key != occupation_key:
            continue
        grouped[(row.series_type, row.occupation_key, row.locality_id)].append(row)

    daily_series: list[DemandForecastSeriesOut] = []
    prof_series: list[DemandForecastSeriesOut] = []
    for (series_type, _occ, _loc), group_rows in grouped.items():
        if not group_rows:
            continue
        forecast = _forecast_series_group(group_rows)
        if series_type == "daily_wage":
            daily_series.append(forecast)
        else:
            prof_series.append(forecast)

    return DemandForecastResponse(
        daily_wage_series=daily_series,
        professional_series=prof_series,
        disclaimer=(
            "Forecasts combine 4-week Moving Average and Holt Exponential Smoothing with 80% uncertainty bands. "
            "Estimates indicate local demand signals, not guaranteed vacancies."
        ),
    )
