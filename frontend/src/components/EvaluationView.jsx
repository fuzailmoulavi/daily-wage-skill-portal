import { BarChart3, CheckCircle2, RefreshCw, XCircle } from "lucide-react";
import { useEffect, useState } from "react";
import { api } from "../api/client";

/**
 * Live evaluation view comparing Weighted Matching Engine vs. Distance-Only Baseline (Slide 10).
 */
export function EvaluationView({ onToast }) {
  const [report, setReport] = useState(null);
  const [loading, setLoading] = useState(false);

  const loadReport = async () => {
    setLoading(true);
    try {
      const data = await api.getEvaluation();
      setReport(data);
    } catch (err) {
      onToast(err.message, true);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadReport();
  }, []);

  if (loading && !report) {
    return <div className="card">Running baseline comparison...</div>;
  }

  if (!report) return null;

  return (
    <div className="stack-lg">
      <div className="card">
        <div className="section-header">
          <div className="row-gap-sm">
            <BarChart3 size={20} />
            <h2>Matching Relevance Evaluation (Slide 10)</h2>
          </div>
          <button
            type="button"
            className="btn-ghost-sm"
            onClick={loadReport}
            disabled={loading}
          >
            <RefreshCw size={14} /> Re-run
          </button>
        </div>
        <p className="muted-sm">
          Compares <strong>0.35S + 0.25L + 0.20A + 0.10E + 0.10W</strong> (with Step 1 eligibility checks) against a simple mandatory-skill + distance-only baseline on {report.total_cases} Bhatkal scenarios.
        </p>

        <div className="kpi-grid">
          <div className="kpi-card kpi-good">
            <span className="kpi-label">Weighted Engine Top-1</span>
            <strong className="kpi-value">
              {Math.round(report.engine_top1_accuracy * 100)}%
            </strong>
          </div>
          <div className="kpi-card">
            <span className="kpi-label">Distance Baseline Top-1</span>
            <strong className="kpi-value">
              {Math.round(report.baseline_top1_accuracy * 100)}%
            </strong>
          </div>
          <div className="kpi-card kpi-good">
            <span className="kpi-label">Exclusion Accuracy</span>
            <strong className="kpi-value">
              {Math.round(report.exclusion_check_rate * 100)}%
            </strong>
          </div>
          <div className="kpi-card">
            <span className="kpi-label">Engine Mean P@3</span>
            <strong className="kpi-value">
              {report.engine_mean_precision_at_3.toFixed(2)}
            </strong>
          </div>
        </div>
      </div>

      <div className="cards-grid">
        {report.cases.map((item, idx) => (
          <article key={idx} className="card">
            <div className="job-card-top">
              <div>
                <h3>{item.name}</h3>
                <p className="muted-sm">
                  Expected #1: <strong>{item.expected_top_worker}</strong>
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
                  <span>Distance Baseline</span>
                </div>
                <ol className="compact-rank">
                  {item.baseline_top_3.map((c, cIdx) => (
                    <li key={cIdx}>
                      <strong>{c.worker_name}</strong> ({c.distance_km} km)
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
                      <strong>{c.worker_name}</strong> — {c.score}% ({c.distance_km} km)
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
