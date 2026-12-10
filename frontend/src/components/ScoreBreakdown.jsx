import { ChevronDown, ChevronUp, Info } from "lucide-react";
import { useState } from "react";

const FACTOR_META = [
  { key: "skill", label: "Skill Fit", weight: "35%" },
  { key: "location", label: "Distance", weight: "25%" },
  { key: "availability", label: "Timing", weight: "20%" },
  { key: "experience", label: "Experience", weight: "10%" },
  { key: "wage", label: "Wage Fit", weight: "10%" },
];

/**
 * Displays match percentage badge and expandable 5-factor breakdown + plain reasons.
 */
export function ScoreBreakdown({ match, defaultOpen = false }) {
  const [open, setOpen] = useState(defaultOpen);

  if (!match) return null;

  const score = Math.round(match.total_score);
  const badgeClass =
    score >= 85 ? "score-high" : score >= 65 ? "score-mid" : "score-low";

  return (
    <div className="score-box">
      <button
        type="button"
        className={`score-pill-btn ${badgeClass}`}
        onClick={() => setOpen((prev) => !prev)}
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
                {FACTOR_META.map((factor) => {
                  const pct = Math.round((match.breakdown[factor.key] || 0) * 100);
                  return (
                    <div key={factor.key} className="factor-row">
                      <div className="factor-label">
                        <span>{factor.label}</span>
                        <span className="factor-weight">{factor.weight}</span>
                      </div>
                      <div className="factor-track">
                        <div
                          className="factor-fill"
                          style={{ width: `${pct}%` }}
                        />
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
                <Info size={13} /> Transparent rule-based score to guide your choice.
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
