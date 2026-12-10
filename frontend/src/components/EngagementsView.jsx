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
import { ScoreBreakdown } from "./ScoreBreakdown";

/**
 * Applications & Invitations tracker with consent-gated phone reveal and completion ratings.
 */
export function EngagementsView({ role, engagements, onRefresh, onToast }) {
  const [statusFilter, setStatusFilter] = useState("all");
  const [busyId, setBusyId] = useState(null);
  const [ratingMap, setRatingMap] = useState({});

  const visible = engagements.filter((eng) =>
    statusFilter === "all" ? true : eng.status === statusFilter
  );

  const handleRespond = async (eng, nextStatus, extra = {}) => {
    setBusyId(eng.id);
    try {
      await api.respondEngagement(eng.id, { status: nextStatus, ...extra });
      onToast(`Request marked as ${nextStatus}!`);
      await onRefresh();
    } catch (err) {
      onToast(err.message, true);
    } finally {
      setBusyId(null);
    }
  };

  const canRespond = (eng) => {
    if (eng.status !== "pending") return false;
    return (
      (role === "worker" && eng.initiated_by === "employer") ||
      (role === "employer" && eng.initiated_by === "worker")
    );
  };

  const canWithdraw = (eng) => {
    if (eng.status !== "pending") return false;
    return (
      (role === "worker" && eng.initiated_by === "worker") ||
      (role === "employer" && eng.initiated_by === "employer")
    );
  };

  return (
    <div className="stack-lg">
      <div className="card filter-card">
        <div className="section-header">
          <h2>{role === "worker" ? "My Applications & Invites" : "Hiring Requests & Bookings"}</h2>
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
            const counterpartPhone =
              role === "worker"
                ? eng.employer_contact_phone
                : eng.worker_contact_phone;

            return (
              <article key={eng.id} className="card">
                <div className="job-card-top">
                  <div>
                    <div className="row-gap-sm">
                      <span className="tag-soft">
                        {eng.initiated_by === "employer"
                          ? "Employer Invite"
                          : "Worker Application"}
                      </span>
                      <span className={`status-pill status-${eng.status}`}>
                        {eng.status.toUpperCase()}
                      </span>
                    </div>
                    <h3>{eng.job_title}</h3>
                    <p className="muted-sm">
                      {role === "worker"
                        ? `Employer: ${eng.employer_org || eng.employer_name}`
                        : `Worker: ${eng.worker_name} (${eng.worker_locality_name})`}
                    </p>
                  </div>

                  <div className="wage-badge">
                    <span>₹{eng.proposed_wage || eng.job_daily_wage}</span>
                    <small>/day</small>
                  </div>
                </div>

                <div className="key-cues">
                  <span>
                    <MapPin size={14} /> {eng.job_locality_name}
                  </span>
                  <span>Date: {eng.job_work_date}</span>
                </div>

                {eng.message && <p className="quote-note">&ldquo;{eng.message}&rdquo;</p>}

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
                        Phone numbers stay hidden until the booking is accepted.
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

                  {eng.status === "accepted" && (
                    <div className="complete-row">
                      <label className="row-gap-sm">
                        <Star size={14} /> Rating:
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
                      <button
                        type="button"
                        className="btn-primary"
                        disabled={busyId === eng.id}
                        onClick={() =>
                          handleRespond(
                            eng,
                            "completed",
                            role === "employer"
                              ? { worker_rating: rating }
                              : { employer_rating: rating }
                          )
                        }
                      >
                        Mark Completed
                      </button>
                    </div>
                  )}

                  {eng.status === "completed" && (
                    <span className="muted-sm">
                      Work completed{" "}
                      {eng.worker_rating ? `• Worker rated ${eng.worker_rating}★` : ""}
                      {eng.employer_rating
                        ? ` • Employer rated ${eng.employer_rating}★`
                        : ""}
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
