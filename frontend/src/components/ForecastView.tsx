import { Info, TrendingUp } from "lucide-react";
import { useEffect, useState } from "react";
import { api } from "../api/client";
import type { DemandForecastResponse, DemandForecastSeries } from "../types";
import { SkeletonCards } from "./SkeletonCards";

interface Props {
  onToast: (msg: string, isError?: boolean) => void;
}

function SeriesCard({ series }: { series: DemandForecastSeries }) {
  const maxVal = Math.max(
    1,
    ...series.points.map((p) => p.upper_bound ?? p.actual ?? p.exp_smoothing ?? 1)
  );

  return (
    <article className="card">
      <div className="job-card-top">
        <div>
          <span className="sector-tag">
            {series.series_type === "daily_wage" ? "Daily-Wage" : "Professional"}
          </span>
          <h3>
            {series.occupation_label} — {series.locality_name}
          </h3>
          <p className="muted-sm">
            Latest: {series.latest_weekly_postings}/wk • Next wk est:{" "}
            <strong>{series.next_week_estimate}</strong> ({series.uncertainty_range})
          </p>
        </div>

        <span
          className={`status-pill ${
            series.trend === "rising"
              ? "status-accepted"
              : series.trend === "cooling"
              ? "status-declined"
              : "status-pending"
          }`}
        >
          {series.trend.toUpperCase()}
        </span>
      </div>

      <div className="mini-chart" aria-label={`Demand chart for ${series.occupation_label}`}>
        {series.points.map((pt) => {
          const val = pt.is_forecast
            ? pt.exp_smoothing || 0
            : pt.actual || 0;
          const heightPct = Math.max(8, Math.round((val / maxVal) * 100));
          return (
            <div key={pt.week_start} className="chart-col" title={`${pt.week_start}: ${val}`}>
              <div
                className={`chart-bar ${pt.is_forecast ? "forecast" : "actual"}`}
                style={{ height: `${heightPct}%` }}
              />
              <span className="chart-lbl">{pt.week_start.slice(5)}</span>
            </div>
          );
        })}
      </div>

      <div className="section-header muted-sm">
        <span>Holdout Backtest MAE: {series.backtest_mae} postings/wk</span>
        <span>Solid = Actual • Striped = 4-wk Forecast</span>
      </div>
    </article>
  );
}

export default function ForecastView({ onToast }: Props) {
  const [data, setData] = useState<DemandForecastResponse | null>(null);
  const [track, setTrack] = useState<"daily_wage" | "professional_project">(
    "daily_wage"
  );
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    setLoading(true);
    api
      .getDemandForecast()
      .then(setData)
      .catch((err) => onToast(err.message, true))
      .finally(() => setLoading(false));
  }, [onToast]);

  if (loading && !data) return <SkeletonCards count={4} />;
  if (!data) return null;

  const list =
    track === "daily_wage" ? data.daily_wage_series : data.professional_series;

  return (
    <div className="stack-lg">
      <div className="card">
        <div className="section-header">
          <div className="row-gap-sm">
            <TrendingUp size={20} />
            <h2>Local Job-Demand Forecasting (Slide 14)</h2>
          </div>
          <div className="segmented-tabs" style={{ minWidth: 260 }}>
            <button
              type="button"
              className={track === "daily_wage" ? "active" : ""}
              onClick={() => setTrack("daily_wage")}
            >
              Daily-Wage
            </button>
            <button
              type="button"
              className={track === "professional_project" ? "active" : ""}
              onClick={() => setTrack("professional_project")}
            >
              Professional
            </button>
          </div>
        </div>
        <p className="score-disclaimer">
          <Info size={14} /> {data.disclaimer}
        </p>
      </div>

      <div className="cards-grid">
        {list.map((series) => (
          <SeriesCard
            key={`${series.series_type}-${series.occupation_key}-${series.locality_name}`}
            series={series}
          />
        ))}
      </div>
    </div>
  );
}
