import {
  Award,
  Calendar,
  CheckCircle2,
  Clock,
  Flag,
  IndianRupee,
  MapPin,
  Phone,
  Send,
  ShieldCheck,
} from "lucide-react";
import { useEffect, useState } from "react";
import { api } from "../api/client";
import { ScoreBreakdown } from "./ScoreBreakdown";
import { SkillIcon } from "./SkillIcon";

/**
 * Employer workspace showing posted jobs and ranked eligible worker recommendations.
 */
export function EmployerMatchesView({
  employerJobs,
  selectedJobId,
  onSelectJobId,
  onRefreshAll,
  onOpenReport,
  onGoToPostJob,
  onToast,
}) {
  const [recs, setRecs] = useState(null);
  const [loading, setLoading] = useState(false);
  const [invitingWorkerId, setInvitingWorkerId] = useState(null);
  const [showExcluded, setShowExcluded] = useState(false);

  const activeJobId = selectedJobId || employerJobs[0]?.id || null;

  const loadRecommendations = async (jobId) => {
    if (!jobId) {
      setRecs(null);
      return;
    }
    setLoading(true);
    try {
      const data = await api.getJobRecommendations(jobId);
      setRecs(data);
    } catch (err) {
      onToast(err.message, true);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadRecommendations(activeJobId);
  }, [activeJobId]);

  const handleInvite = async (worker) => {
    if (!recs?.job) return;
    setInvitingWorkerId(worker.worker_id);
    try {
      await api.createEngagement({
        job_id: recs.job.id,
        worker_id: worker.worker_id,
        initiated_by: "employer",
        proposed_wage: recs.job.daily_wage,
        message: `Invited for ${recs.job.title} at ₹${recs.job.daily_wage}/day in ${recs.job.locality.name}.`,
      });
      onToast(`Invitation sent to ${worker.name}!`);
      await loadRecommendations(recs.job.id);
      await onRefreshAll();
    } catch (err) {
      onToast(err.message, true);
    } finally {
      setInvitingWorkerId(null);
    }
  };

  if (employerJobs.length === 0) {
    return (
      <div className="card empty-card">
        <h2>No jobs posted yet</h2>
        <p className="muted-sm">
          Post your first daily-wage job to see eligible nearby workers ranked automatically.
        </p>
        <button type="button" className="btn-primary" onClick={onGoToPostJob}>
          Post a Job
        </button>
      </div>
    );
  }

  const eligible = recs?.eligible_matches || [];
  const excluded = recs?.excluded_candidates || [];

  return (
    <div className="stack-lg">
      <div className="card">
        <div className="section-header">
          <h2>Your Posted Jobs ({employerJobs.length})</h2>
          <button type="button" className="btn-ghost-sm" onClick={onGoToPostJob}>
            + Post New Job
          </button>
        </div>

        <div className="job-selector-row">
          {employerJobs.map((job) => (
            <button
              key={job.id}
              type="button"
              className={`job-tab-btn ${activeJobId === job.id ? "active" : ""}`}
              onClick={() => onSelectJobId(job.id)}
            >
              <div className="job-tab-title">{job.title}</div>
              <div className="job-tab-meta">
                <span>₹{job.daily_wage}/day</span>
                <span>•</span>
                <span>{job.work_date}</span>
                <span className={`status-dot status-${job.status}`}>
                  {job.status}
                </span>
              </div>
            </button>
          ))}
        </div>
      </div>

      {recs?.job && (
        <div className="card job-summary-strip">
          <div>
            <h3>{recs.job.title}</h3>
            <div className="key-cues">
              <span>
                <IndianRupee size={14} /> ₹{recs.job.daily_wage}/day
              </span>
              <span>
                <MapPin size={14} /> {recs.job.locality.name}
              </span>
              <span>
                <Calendar size={14} /> {recs.job.work_date} ({recs.job.duration_days}d)
              </span>
              <span>
                <Clock size={14} /> {recs.job.hours_per_day} hrs •{" "}
                {recs.job.shift.replace("_", " ")}
              </span>
            </div>
          </div>
          <span className={`status-pill status-${recs.job.status}`}>
            {recs.job.status.toUpperCase()}
          </span>
        </div>
      )}

      <div className="section-header">
        <h2>Ranked Eligible Candidates ({eligible.length})</h2>
        <span className="muted-sm">
          Sorted by 0.35S + 0.25L + 0.20A + 0.10E + 0.10W
        </span>
      </div>

      {loading ? (
        <div className="card">Calculating local skill matches...</div>
      ) : eligible.length === 0 ? (
        <div className="card empty-card">
          <p>No eligible workers match this job right now.</p>
          <p className="muted-sm">
            Check the filtered-out list below to see whether travel radius, date conflicts, or skills excluded candidates.
          </p>
        </div>
      ) : (
        <div className="cards-grid">
          {eligible.map(({ worker, match, existing_engagement_status }, idx) => (
            <article key={worker.worker_id} className="card worker-card">
              <div className="job-card-top">
                <div>
                  <div className="row-gap-sm">
                    <span className="rank-badge">#{idx + 1}</span>
                    {worker.is_verified && (
                      <span className="verified-tag">
                        <ShieldCheck size={13} /> Verified
                      </span>
                    )}
                    <span className="tag-soft">
                      <Award size={12} /> {worker.completed_jobs_count} jobs
                      {worker.avg_rating ? ` (${worker.avg_rating}★)` : ""}
                    </span>
                  </div>
                  <h3>{worker.name}</h3>
                  <p className="muted-sm">
                    <MapPin size={13} /> {worker.locality.name} •{" "}
                    <strong>{match.distance_km} km</strong> • {worker.experience_years} yrs exp
                  </p>
                </div>

                <div className="wage-badge">
                  <IndianRupee size={16} />
                  <span>{worker.expected_daily_wage}</span>
                  <small>/day</small>
                </div>
              </div>

              <div className="skill-badges">
                {worker.skills.map((sk) => (
                  <span
                    key={sk.skill_id}
                    className={`skill-badge ${sk.is_primary ? "mandatory" : ""}`}
                  >
                    <SkillIcon iconKey={sk.icon_key} size={14} />
                    {sk.name}
                    {sk.is_primary ? " ★" : ""}
                  </span>
                ))}
              </div>

              {worker.bio_note && <p className="muted-sm">{worker.bio_note}</p>}

              <ScoreBreakdown match={match} defaultOpen={idx === 0} />

              <div className="card-actions">
                {worker.phone ? (
                  <a href={`tel:${worker.phone}`} className="btn-success-link">
                    <Phone size={15} /> {worker.phone}
                  </a>
                ) : (
                  <span className="muted-sm">
                    Phone: {worker.masked_phone} (unlocks on accept)
                  </span>
                )}

                <div className="row-gap-sm">
                  {existing_engagement_status ? (
                    <span className={`status-pill status-${existing_engagement_status}`}>
                      <CheckCircle2 size={14} />{" "}
                      {existing_engagement_status.toUpperCase()}
                    </span>
                  ) : (
                    <button
                      type="button"
                      className="btn-primary"
                      disabled={
                        recs?.job?.status !== "open" ||
                        invitingWorkerId === worker.worker_id
                      }
                      onClick={() => handleInvite(worker)}
                    >
                      <Send size={14} />{" "}
                      {invitingWorkerId === worker.worker_id
                        ? "Inviting..."
                        : "Invite Worker"}
                    </button>
                  )}

                  <button
                    type="button"
                    className="btn-ghost-sm"
                    onClick={() =>
                      onOpenReport({
                        type: "user",
                        id: worker.user_id,
                        label: worker.name,
                      })
                    }
                  >
                    <Flag size={14} />
                  </button>
                </div>
              </div>
            </article>
          ))}
        </div>
      )}

      {excluded.length > 0 && (
        <div className="card">
          <button
            type="button"
            className="btn-link"
            onClick={() => setShowExcluded((prev) => !prev)}
          >
            {showExcluded
              ? `Hide ${excluded.length} filtered-out workers`
              : `Show ${excluded.length} workers excluded by Step 1 eligibility`}
          </button>

          {showExcluded && (
            <div className="excluded-list">
              {excluded.map(({ worker, match }) => (
                <div key={worker.worker_id} className="excluded-item">
                  <div>
                    <strong>{worker.name}</strong> ({worker.locality.name},{" "}
                    {match.distance_km} km, status: {worker.availability_status})
                  </div>
                  <ScoreBreakdown match={match} />
                </div>
              ))}
            </div>
          )}
        </div>
      )}
    </div>
  );
}
