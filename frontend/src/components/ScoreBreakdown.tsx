import { ChevronDown, ChevronUp, Info } from "lucide-react";
import { useState } from "react";
import type { MatchExplanation } from "../types";

const FACTOR_LABELS: Record<string, string> = {
  skill: "Skill Fit",
  distance: "Distance",
  wage: "Wage Fit",
  experience: "Experience",
  availability: "Timing",
  qualification: "Qualification",
  specialization: "Specialization",
  portfolio: "Portfolio",
  location: "Location",
  fee: "Fee Fit",
};

interface Props {
  match: MatchExplanation | null | undefined;
  defaultOpen?: boolean;
  onExpand?: () => void;
}

export function ScoreBreakdown({ match, defaultOpen = false, onExpand }: Props) {
  const [open, setOpen] = useState(defaultOpen);
  if (!match) return null;

  const score = Math.round(match.total_score);
  const badgeClass =
    score >= 85 ? "score-high" : score >= 65 ? "score-mid" : "score-low";
  const factorKeys = Object.keys(match.breakdown);

  const toggle = () => {
    const next = !open;
    setOpen(next);
    if (next && onExpand) onExpand();
  };

  return (
    <div className="score-box">
      <button
        type="button"
        className={`score-pill-btn ${badgeClass}`}
        onClick={toggle}
        aria-expanded={open}
      >
        <span className="score-pill-value">
          {match.eligible ? `${score}% Match` : "Filtered Out"}
        </span>
        <span className="score-pill-sub">
          {match.eligible ? "Why this match?" : "See reason"}
        </span>
        {open ? <ChevronUp size={16} /> : <ChevronDown size={16} />}
      </button>

      {open && (
        <div className="score-details">
          {match.eligible ? (
            <>
              <div className="factor-bars">
                {factorKeys.map((key) => {
                  const pct = Math.round((match.breakdown[key] || 0) * 100);
                  const weightPct = Math.round(
                    ((match.weights_used && match.weights_used[key]) || 0) * 100
                  );
                  return (
                    <div key={key} className="factor-row">
                      <div className="factor-label">
                        <span>{FACTOR_LABELS[key] || key}</span>
                        <span className="factor-weight">{weightPct}%</span>
                      </div>
                      <div className="factor-track">
                        <div className="factor-fill" style={{ width: `${pct}%` }} />
                      </div>
                      <span className="factor-pct">{pct}%</span>
                    </div>
                  );
                })}
              </div>
              <ul className="reason-list">
                {match.reasons.map((reason, idx) => (
                  <li key={idx}>{reason}</li>
                ))}
              </ul>
              <p className="score-disclaimer">
                <Info size={13} /> Transparent rule-based decision aid — you make the final decision.
              </p>
            </>
          ) : (
            <ul className="reason-list reason-excluded">
              {match.exclusion_reasons.map((reason, idx) => (
                <li key={idx}>{reason}</li>
              ))}
            </ul>
          )}
        </div>
      )}
    </div>
  );
}
