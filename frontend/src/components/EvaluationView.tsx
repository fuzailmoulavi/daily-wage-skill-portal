import {
  Activity,
  BarChart3,
  CheckCircle2,
  RefreshCw,
  XCircle,
} from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { api } from "../api/client";
import type { EvaluationReport, InteractionSummary } from "../types";
import { SkeletonCards } from "./SkeletonCards";

interface Props {
  onToast: (msg: string, isError?: boolean) => void;
}

export default function EvaluationView({ onToast }: Props) {
  const [report, setReport] = useState<EvaluationReport | null>(null);
  const [intel, setIntel] = useState<InteractionSummary | null>(null);
  const [loading, setLoading] = useState(false);

  const loadData = useCallback(async () => {
    setLoading(true);
    try {
      const [ev, summary] = await Promise.all([
        api.getEvaluation(),
        api.getIntelligenceSummary(),
      ]);
      setReport(ev);
      setIntel(summary);
    } catch (err) {
      onToast(err instanceof Error ? err.message : "Load failed", true);
    } finally {
      setLoading(false);
    }
  }, [onToast]);

  useEffect(() => {
    loadData();
  }, [loadData]);

  if (loading && !report) {
    return <SkeletonCards count={4} />;
  }

  if (!report) return null;

  return (
    <div className="stack-lg">
      <div className="card">
        <div className="section-header">
          <div className="row-gap-sm">
            <BarChart3 size={20} />
            <h2>Dual-Engine Match Evaluation (Daily-Wage &amp; Projects)</h2>
          </div>
          <button
            type="button"
            className="btn-ghost-sm"
            onClick={loadData}
            disabled={loading}
          >
            <RefreshCw size={14} /> Re-run
          </button>
        </div>
        <p className="muted-sm">
          Evaluates <strong>Daily-Wage</strong> (<code>0.35S + 0.20D + 0.20W + 0.15E + 0.10A</code>) and{" "}
          <strong>Professional Projects</strong> (<code>0.25Q + 0.25Sp + 0.20E + 0.15Pf + 0.05L + 0.05F + 0.05A</code>) against naive distance-only baselines across {report.total_cases} scenarios.
        </p>

        <div className="kpi-grid">
          <div className="kpi-card kpi-good">
            <span className="kpi-label">Engine Top-1 Accuracy</span>
            <strong className="kpi-value">
              {Math.round(report.engine_top1_accuracy * 100)}%
            </strong>
          </div>
          <div className="kpi-card">
            <span className="kpi-label">Baseline Top-1 Accuracy</span>
            <strong className="kpi-value">
              {Math.round(report.baseline_top1_accuracy * 100)}%
            </strong>
          </div>
          <div className="kpi-card kpi-good">
            <span className="kpi-label">Engine Mean NDCG@3</span>
            <strong className="kpi-value">
              {report.engine_mean_ndcg_at_3.toFixed(3)}
            </strong>
          </div>
          <div className="kpi-card kpi-good">
            <span className="kpi-label">Hard Exclusion Accuracy</span>
            <strong className="kpi-value">
              {Math.round(report.exclusion_check_rate * 100)}%
            </strong>
          </div>
        </div>
      </div>

      {intel && (
        <div className="card">
          <div className="section-header">
            <div className="row-gap-sm">
              <Activity size={18} />
              <h3>Cold-Start &amp; Interaction Intelligence (Slide 13)</h3>
            </div>
            <span
              className={`status-pill ${
                intel.ml_active ? "status-accepted" : "status-pending"
              }`}
            >
              {intel.ml_active ? "ML RERANK READY" : "RULE-BASED COLD START"}
            </span>
          </div>
          <p className="muted-sm">{intel.strategy_note}</p>
          <div className="wage-filter-row">
            {Object.entries(intel.counts_by_action).map(([action, count]) => (
              <span key={action} className="tag-soft">
                {action}: {count}
              </span>
            ))}
          </div>
        </div>
      )}

      <div className="cards-grid">
        {report.cases.map((item, idx) => (
          <article key={idx} className="card">
            <div className="job-card-top">
              <div>
                <div className="row-gap-sm">
                  <span className="sector-tag">
                    {item.context === "daily_wage" ? "Daily-Wage" : "Project"}
                  </span>
                </div>
                <h3>{item.name}</h3>
                <p className="muted-sm">
                  Expected #1: <strong>{item.expected_top_candidate}</strong> • NDCG@3:{" "}
                  {item.engine_ndcg_at_3.toFixed(2)} vs{" "}
                  {item.baseline_ndcg_at_3.toFixed(2)}
                </p>
              </div>
              <span
                className={`status-pill ${
                  item.engine_top1_hit ? "status-accepted" : "status-declined"
                }`}
              >
                {item.engine_top1_hit ? "TOP-1 PASS" : "MISS"}
              </span>
            </div>

            <div className="compare-cols">
              <div className="compare-col">
                <div className="compare-title">
                  {item.baseline_top1_hit ? (
                    <CheckCircle2 size={15} className="text-green" />
                  ) : (
                    <XCircle size={15} className="text-red" />
                  )}
                  <span>Baseline</span>
                </div>
                <ol className="compact-rank">
                  {item.baseline_top_3.map((c, cIdx) => (
                    <li key={cIdx}>
                      <strong>{c.candidate_name}</strong> ({c.distance_km} km)
                    </li>
                  ))}
                </ol>
              </div>

              <div className="compare-col">
                <div className="compare-title">
                  {item.engine_top1_hit ? (
                    <CheckCircle2 size={15} className="text-green" />
                  ) : (
                    <XCircle size={15} className="text-red" />
                  )}
                  <span>Weighted Engine</span>
                </div>
                <ol className="compact-rank">
                  {item.engine_top_3.map((c, cIdx) => (
                    <li key={cIdx}>
                      <strong>{c.candidate_name}</strong> — {c.score}% ({c.distance_km} km)
                    </li>
                  ))}
                </ol>
              </div>
            </div>

            <p className="muted-sm">{item.notes}</p>
          </article>
        ))}
      </div>
    </div>
  );
}
