import { RotateCcw, Sliders, X } from "lucide-react";
import { useEffect, useState } from "react";
import { api } from "../api/client";
import type { MatchingContextType } from "../types";

const LABELS: Record<string, string> = {
  skill: "Skill Fit",
  distance: "Distance",
  wage: "Wage Fit",
  experience: "Experience",
  availability: "Availability",
  qualification: "Qualification",
  specialization: "Specialization",
  portfolio: "Portfolio",
  location: "Location",
  fee: "Fee Fit",
};

interface Props {
  isOpen: boolean;
  context: MatchingContextType;
  onClose: () => void;
  onSaved: () => Promise<void>;
  onToast: (msg: string, isError?: boolean) => void;
}

export default function PreferencesModal({
  isOpen,
  context,
  onClose,
  onSaved,
  onToast,
}: Props) {
  const [weightsPct, setWeightsPct] = useState<Record<string, number>>({});
  const [hardFilters, setHardFilters] = useState<Record<string, unknown>>({});
  const [loading, setLoading] = useState(false);
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    if (!isOpen) return;
    setLoading(true);
    api
      .getPreferences(context)
      .then((pref) => {
        const pct: Record<string, number> = {};
        Object.entries(pref.weights).forEach(([k, v]) => {
          pct[k] = Math.round(v * 100);
        });
        setWeightsPct(pct);
        setHardFilters(pref.hard_filters || {});
      })
      .catch((err) => onToast(err.message, true))
      .finally(() => setLoading(false));
  }, [isOpen, context, onToast]);

  if (!isOpen) return null;

  const totalPct = Object.values(weightsPct).reduce((acc, v) => acc + v, 0);

  const handleNormalize = () => {
    const keys = Object.keys(weightsPct);
    const sum = totalPct || 1;
    const next: Record<string, number> = {};
    let running = 0;
    keys.forEach((k, idx) => {
      if (idx === keys.length - 1) {
        next[k] = Math.max(0, 100 - running);
      } else {
        const val = Math.round((weightsPct[k] / sum) * 100);
        next[k] = val;
        running += val;
      }
    });
    setWeightsPct(next);
  };

  const handleSave = async () => {
    if (Math.abs(totalPct - 100) > 1) {
      onToast("Weights must total 100%. Click 'Auto-Balance 100%' first.", true);
      return;
    }
    setSaving(true);
    try {
      const normalized: Record<string, number> = {};
      Object.entries(weightsPct).forEach(([k, v]) => {
        normalized[k] = Number((v / totalPct).toFixed(4));
      });
      await api.savePreferences(context, {
        weights: normalized,
        hard_filters: hardFilters,
      });
      onToast("Personalized matching weights & hard filters saved!");
      await onSaved();
      onClose();
    } catch (err) {
      onToast(err instanceof Error ? err.message : "Save failed", true);
    } finally {
      setSaving(false);
    }
  };

  const handleReset = async () => {
    setSaving(true);
    try {
      await api.resetPreferences(context);
      onToast("Preferences reset to recommended defaults.");
      await onSaved();
      onClose();
    } catch (err) {
      onToast(err instanceof Error ? err.message : "Reset failed", true);
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="modal-backdrop" role="dialog" aria-modal="true">
      <div className="modal-card">
        <div className="modal-header">
          <div className="row-gap-sm">
            <Sliders size={18} />
            <h2>
              Personalize Matching (
              {context === "daily_wage" ? "Daily-Wage" : "Projects"})
            </h2>
          </div>
          <button type="button" className="icon-btn" onClick={onClose} aria-label="Close">
            <X size={20} />
          </button>
        </div>

        <p className="muted-sm">
          Stored per account and matching context. Mandatory eligibility rules stay independent of ranking weights.
        </p>

        {loading ? (
          <p>Loading preferences...</p>
        ) : (
          <div className="form-stack">
            <div className="section-header">
              <strong>Ranking Priority Weights</strong>
              <span
                className={`status-pill ${
                  totalPct === 100 ? "status-accepted" : "status-declined"
                }`}
              >
                Total: {totalPct}%
              </span>
            </div>

            {Object.entries(weightsPct).map(([key, val]) => (
              <label key={key}>
                <div className="section-header">
                  <span>{LABELS[key] || key}</span>
                  <strong>{val}%</strong>
                </div>
                <input
                  type="range"
                  min={0}
                  max={70}
                  step={5}
                  value={val}
                  onChange={(e) =>
                    setWeightsPct({
                      ...weightsPct,
                      [key]: Number(e.target.value),
                    })
                  }
                />
              </label>
            ))}

            {totalPct !== 100 && (
              <button
                type="button"
                className="btn-ghost-sm"
                onClick={handleNormalize}
              >
                Auto-Balance to 100%
              </button>
            )}

            <div className="score-box">
              <strong>Independent Hard Constraints</strong>
              <div className="form-grid-2" style={{ marginTop: 8 }}>
                <label>
                  Max Distance (km)
                  <input
                    type="number"
                    min={1}
                    max={100}
                    placeholder="No extra cap"
                    value={String(hardFilters.max_distance_km ?? "")}
                    onChange={(e) =>
                      setHardFilters({
                        ...hardFilters,
                        max_distance_km: e.target.value
                          ? Number(e.target.value)
                          : undefined,
                      })
                    }
                  />
                </label>

                {context === "daily_wage" ? (
                  <label>
                    Max Expected Wage (INR/day)
                    <input
                      type="number"
                      min={200}
                      max={10000}
                      placeholder="Any wage"
                      value={String(hardFilters.max_daily_wage ?? "")}
                      onChange={(e) =>
                        setHardFilters({
                          ...hardFilters,
                          max_daily_wage: e.target.value
                            ? Number(e.target.value)
                            : undefined,
                        })
                      }
                    />
                  </label>
                ) : (
                  <label>
                    Strict Budget Ceiling (INR)
                    <input
                      type="number"
                      min={5000}
                      max={10000000}
                      placeholder="Use project budget"
                      value={String(hardFilters.max_budget ?? "")}
                      onChange={(e) =>
                        setHardFilters({
                          ...hardFilters,
                          max_budget: e.target.value
                            ? Number(e.target.value)
                            : undefined,
                        })
                      }
                    />
                  </label>
                )}
              </div>

              <label className="checkbox-inline" style={{ marginTop: 10 }}>
                <input
                  type="checkbox"
                  checked={Boolean(hardFilters.verified_only)}
                  onChange={(e) =>
                    setHardFilters({
                      ...hardFilters,
                      verified_only: e.target.checked,
                    })
                  }
                />
                <span>Verified accounts only</span>
              </label>
            </div>

            <div className="card-actions">
              <button
                type="button"
                className="btn-ghost-sm"
                disabled={saving}
                onClick={handleReset}
              >
                <RotateCcw size={14} /> Reset Defaults
              </button>
              <button
                type="button"
                className="btn-primary"
                disabled={saving}
                onClick={handleSave}
              >
                {saving ? "Saving..." : "Save Preferences"}
              </button>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
