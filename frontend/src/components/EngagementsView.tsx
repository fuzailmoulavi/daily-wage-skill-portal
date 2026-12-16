import {
  Check,
  CheckCircle2,
  Lock,
  MapPin,
  Phone,
  Star,
  X,
} from "lucide-react";
import { useState } from "react";
import { api } from "../api/client";
import type { Engagement, RoleType } from "../types";
import { ScoreBreakdown } from "./ScoreBreakdown";

interface Props {
  role: RoleType;
  engagements: Engagement[];
  onRefresh: () => Promise<void>;
  onToast: (msg: string, isError?: boolean) => void;
}

export function EngagementsView({ role, engagements, onRefresh, onToast }: Props) {
  const [statusFilter, setStatusFilter] = useState("all");
  const [busyId, setBusyId] = useState<number | null>(null);
  const [ratingMap, setRatingMap] = useState<Record<number, number>>({});
  const [commentMap, setCommentMap] = useState<Record<number, string>>({});

  const visible = engagements.filter((eng) =>
    statusFilter === "all" ? true : eng.status === statusFilter
  );

  const handleRespond = async (
    eng: Engagement,
    nextStatus: string,
    extra: Record<string, unknown> = {}
  ) => {
    setBusyId(eng.id);
    try {
      await api.respondEngagement(eng.id, { status: nextStatus, ...extra });
      onToast(`Updated to ${nextStatus}!`);
      await onRefresh();
    } catch (err) {
      onToast(err instanceof Error ? err.message : "Action failed", true);
    } finally {
      setBusyId(null);
    }
  };

  const isCandidateRole = role === "worker" || role === "professional";

  const canRespond = (eng: Engagement) => {
    if (eng.status !== "pending") return false;
    return (
      (role === "worker" && eng.initiated_by === "employer") ||
      (role === "employer" && eng.initiated_by === "worker") ||
      (role === "professional" && eng.initiated_by === "client") ||
      (role === "client" && eng.initiated_by === "professional")
    );
  };

  const canWithdraw = (eng: Engagement) => {
    if (eng.status !== "pending") return false;
    return eng.initiated_by === role;
  };

  return (
    <div className="stack-lg">
      <div className="card filter-card">
        <div className="section-header">
          <h2>
            {isCandidateRole
              ? "My Applications & Invitations"
              : "Hiring Requests & Active Teams"}
          </h2>
          <span className="muted-sm">{engagements.length} total</span>
        </div>

        <div className="wage-filter-row">
          {["all", "pending", "accepted", "completed", "declined"].map((st) => (
            <button
              key={st}
              type="button"
              className={`mini-chip ${statusFilter === st ? "active" : ""}`}
              onClick={() => setStatusFilter(st)}
            >
              {st.toUpperCase()}
            </button>
          ))}
        </div>
      </div>

      {visible.length === 0 ? (
        <div className="card empty-card">
          <p>No requests in this status.</p>
        </div>
      ) : (
        <div className="cards-grid">
          {visible.map((eng) => {
            const rating = ratingMap[eng.id] ?? 5;
            const counterpartPhone = isCandidateRole
              ? eng.owner_contact_phone
              : eng.candidate_contact_phone;

            return (
              <article key={eng.id} className="card">
                <div className="job-card-top">
                  <div>
                    <div className="row-gap-sm">
                      <span className="sector-tag">{eng.opportunity_type}</span>
                      <span className="tag-soft">
                        {eng.initiated_by === "employer" ||
                        eng.initiated_by === "client"
                          ? "Direct Invite"
                          : "Application"}
                      </span>
                      <span className={`status-pill status-${eng.status}`}>
                        {eng.status.toUpperCase()}
                      </span>
                    </div>
                    <h3>{eng.opportunity_title}</h3>
                    <p className="muted-sm">
                      {isCandidateRole
                        ? `Posted by: ${eng.owner_org || eng.owner_name}`
                        : `Candidate: ${eng.candidate_name} (${eng.candidate_locality_name})`}
                    </p>
                  </div>

                  <div className="wage-badge">
                    <span>{eng.opportunity_budget_label}</span>
                  </div>
                </div>

                <div className="key-cues">
                  <span>
                    <MapPin size={14} /> {eng.locality_name}
                  </span>
                  <span>Start: {eng.opportunity_date}</span>
                </div>

                {eng.message && (
                  <p className="quote-note">&ldquo;{eng.message}&rdquo;</p>
                )}

                {eng.match_explanation && (
                  <ScoreBreakdown match={eng.match_explanation} />
                )}

                <div className="contact-box">
                  {eng.contact_shared && counterpartPhone ? (
                    <div className="contact-unlocked">
                      <CheckCircle2 size={16} />
                      <span>Contact unlocked with mutual consent:</span>
                      <a href={`tel:${counterpartPhone}`} className="btn-success-link">
                        <Phone size={14} /> {counterpartPhone}
                      </a>
                    </div>
                  ) : (
                    <div className="contact-locked">
                      <Lock size={14} />
                      <span>
                        Phone numbers remain hidden until accepted.
                      </span>
                    </div>
                  )}
                </div>

                <div className="card-actions">
                  {canRespond(eng) && (
                    <div className="row-gap-sm">
                      <button
                        type="button"
                        className="btn-primary"
                        disabled={busyId === eng.id}
                        onClick={() => handleRespond(eng, "accepted")}
                      >
                        <Check size={15} /> Accept
                      </button>
                      <button
                        type="button"
                        className="btn-danger-outline"
                        disabled={busyId === eng.id}
                        onClick={() => handleRespond(eng, "declined")}
                      >
                        <X size={15} /> Decline
                      </button>
                    </div>
                  )}

                  {canWithdraw(eng) && (
                    <button
                      type="button"
                      className="btn-ghost-sm"
                      disabled={busyId === eng.id}
                      onClick={() => handleRespond(eng, "withdrawn")}
                    >
                      Withdraw Request
                    </button>
                  )}

                  {(eng.status === "accepted" ||
                    (eng.status === "completed" && !eng.my_review_submitted)) && (
                    <div className="complete-row">
                      <label className="row-gap-sm">
                        <Star size={14} />
                        <select
                          value={rating}
                          onChange={(e) =>
                            setRatingMap({
                              ...ratingMap,
                              [eng.id]: Number(e.target.value),
                            })
                          }
                        >
                          {[5, 4, 3, 2, 1].map((n) => (
                            <option key={n} value={n}>
                              {n} ★
                            </option>
                          ))}
                        </select>
                      </label>
                      <input
                        className="review-input"
                        placeholder="Short review..."
                        value={commentMap[eng.id] || ""}
                        onChange={(e) =>
                          setCommentMap({
                            ...commentMap,
                            [eng.id]: e.target.value,
                          })
                        }
                      />
                      <button
                        type="button"
                        className="btn-primary"
                        disabled={busyId === eng.id}
                        onClick={() =>
                          handleRespond(eng, "completed", {
                            rating,
                            review_comment: commentMap[eng.id] || undefined,
                          })
                        }
                      >
                        {eng.status === "accepted"
                          ? "Complete & Review"
                          : "Submit Review"}
                      </button>
                    </div>
                  )}

                  {eng.status === "completed" && eng.my_review_submitted && (
                    <span className="verified-tag">
                      <CheckCircle2 size={14} /> Completed &amp; Reviewed
                    </span>
                  )}
                </div>
              </article>
            );
          })}
        </div>
      )}
    </div>
  );
}
