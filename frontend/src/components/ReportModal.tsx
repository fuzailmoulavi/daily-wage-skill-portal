import { Flag, X } from "lucide-react";
import { FormEvent, useState } from "react";
import { api } from "../api/client";

const REASONS = [
  "Unclear or unfair wage/fee terms",
  "Suspicious or fake listing",
  "Missing required license or safety concern",
  "Payment or contract dispute",
];

export interface ReportTarget {
  type: "job" | "project" | "account";
  id: number;
  label: string;
}

interface Props {
  target: ReportTarget | null;
  onClose: () => void;
  onSubmitted: () => void;
}

export function ReportModal({ target, onClose, onSubmitted }: Props) {
  const [reason, setReason] = useState(REASONS[0]);
  const [details, setDetails] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");

  if (!target) return null;

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    setSubmitting(true);
    setError("");
    try {
      await api.submitReport({
        target_type: target.type,
        target_id: target.id,
        reason,
        details: details.trim() || null,
      });
      onSubmitted();
      onClose();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to submit report");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="modal-backdrop" role="dialog" aria-modal="true">
      <div className="modal-card">
        <div className="modal-header">
          <div className="row-gap">
            <Flag size={18} />
            <h2>Report {target.label}</h2>
          </div>
          <button type="button" className="icon-btn" onClick={onClose} aria-label="Close">
            <X size={20} />
          </button>
        </div>

        {error && <div className="alert-error">{error}</div>}

        <form className="form-stack" onSubmit={handleSubmit}>
          <label>
            Reason
            <select value={reason} onChange={(e) => setReason(e.target.value)}>
              {REASONS.map((item) => (
                <option key={item} value={item}>
                  {item}
                </option>
              ))}
            </select>
          </label>
          <label>
            Details (optional)
            <textarea
              rows={3}
              value={details}
              onChange={(e) => setDetails(e.target.value)}
              placeholder="Share short factual details to help review this issue..."
            />
          </label>
          <button type="submit" className="btn-danger" disabled={submitting}>
            {submitting ? "Submitting..." : "Submit Safety Report"}
          </button>
        </form>
      </div>
    </div>
  );
}
