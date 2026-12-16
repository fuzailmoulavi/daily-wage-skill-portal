import {
  Calendar,
  CheckCircle2,
  Clock,
  Flag,
  IndianRupee,
  MapPin,
  Search,
  ShieldCheck,
  Sliders,
  WifiOff,
} from "lucide-react";
import { useState } from "react";
import { api } from "../api/client";
import type {
  Job,
  QueuedAction,
  Taxonomy,
  WorkerProfile,
  WorkerRecommendationsResponse,
} from "../types";
import { enqueueOfflineAction } from "../utils/offline";
import type { ReportTarget } from "./ReportModal";
import { ScoreBreakdown } from "./ScoreBreakdown";
import { SkillIcon } from "./SkillIcon";

interface Props {
  workerData: WorkerProfile | null;
  recommendations: WorkerRecommendationsResponse | null;
  taxonomy: Taxonomy;
  sectorFilter: string;
  onSectorChange: (val: string) => void;
  minWageFilter: number;
  onMinWageChange: (val: number) => void;
  searchQuery: string;
  onSearchChange: (val: string) => void;
  queuedActions: QueuedAction[];
  onQueueUpdated: () => void;
  onOpenPreferences: () => void;
  onRefresh: () => Promise<void>;
  onOpenReport: (target: ReportTarget) => void;
  onToast: (msg: string, isError?: boolean) => void;
}

export function WorkerJobsView({
  workerData,
  recommendations,
  taxonomy,
  sectorFilter,
  onSectorChange,
  minWageFilter,
  onMinWageChange,
  searchQuery,
  onSearchChange,
  queuedActions,
  onQueueUpdated,
  onOpenPreferences,
  onRefresh,
  onOpenReport,
  onToast,
}: Props) {
  const [applyingJobId, setApplyingJobId] = useState<number | null>(null);
  const [proposedWages, setProposedWages] = useState<Record<number, string>>({});
  const [showExcluded, setShowExcluded] = useState(false);

  if (!workerData) return null;

  const eligible = recommendations?.eligible_matches || [];
  const excluded = recommendations?.excluded_jobs || [];

  const handleApply = async (job: Job) => {
    const customWage = proposedWages[job.id];
    const payload = {
      opportunity_type: "job",
      job_id: job.id,
      proposed_amount: customWage ? Number(customWage) : job.daily_wage,
      message: `Interested in ${job.title} (${workerData.experience_years} yrs experience).`,
    };

    if (!navigator.onLine) {
      enqueueOfflineAction({
        account_id: workerData.account_id,
        label: `Apply to "${job.title}"`,
        endpoint: "/engagements",
        method: "POST",
        body: payload,
      });
      onQueueUpdated();
      onToast("Offline: Application queued as Pending Sync.");
      return;
    }

    setApplyingJobId(job.id);
    try {
      await api.createEngagement(payload);
      onToast(`Applied for "${job.title}"!`);
      await onRefresh();
    } catch (err) {
      if (err instanceof TypeError) {
        enqueueOfflineAction({
          account_id: workerData.account_id,
          label: `Apply to "${job.title}"`,
          endpoint: "/engagements",
          method: "POST",
          body: payload,
        });
        onQueueUpdated();
        onToast("Network unavailable: Saved application as Pending Sync.");
      } else {
        onToast(err instanceof Error ? err.message : "Apply failed", true);
      }
    } finally {
      setApplyingJobId(null);
    }
  };

  const isQueuedForJob = (jobId: number) =>
    queuedActions.some(
      (q) =>
        q.account_id === workerData.account_id &&
        q.endpoint === "/engagements" &&
        q.body.job_id === jobId
    );

  return (
    <div className="stack-lg">
      <div className="card filter-card">
        <div className="search-row">
          <div className="search-box">
            <Search size={16} />
            <input
              type="search"
              value={searchQuery}
              onChange={(e) => onSearchChange(e.target.value)}
              placeholder="Search jobs, tasks, or Bhatkal area..."
              aria-label="Search daily jobs"
            />
          </div>
          <button
            type="button"
            className="btn-ghost-sm"
            onClick={onOpenPreferences}
          >
            <Sliders size={15} /> Priorities
          </button>
        </div>

        <div className="sector-pills">
          <button
            type="button"
            className={`sector-pill ${sectorFilter === "" ? "active" : ""}`}
            onClick={() => onSectorChange("")}
          >
            All Work
          </button>
          {taxonomy.sectors.map((sec) => (
            <button
              key={sec.slug}
              type="button"
              className={`sector-pill ${sectorFilter === sec.slug ? "active" : ""}`}
              onClick={() => onSectorChange(sec.slug)}
            >
              <SkillIcon iconKey={sec.icon_key} size={15} />
              <span>{sec.name}</span>
            </button>
          ))}
        </div>

        <div className="wage-filter-row">
          <span className="muted-sm">Min Daily Pay:</span>
          {[0, 550, 700, 850].map((val) => (
            <button
              key={val}
              type="button"
              className={`mini-chip ${minWageFilter === val ? "active" : ""}`}
              onClick={() => onMinWageChange(val)}
            >
              {val === 0 ? "Any" : `₹${val}+`}
            </button>
          ))}
        </div>
      </div>

      <div className="section-header">
        <h2>Recommended Daily Jobs ({eligible.length})</h2>
        <span className="muted-sm">
          Within {workerData.travel_radius_km} km of {workerData.locality.name}
        </span>
      </div>

      {eligible.length === 0 ? (
        <div className="card empty-card">
          <p>No eligible open jobs match your filters, schedule, or radius.</p>
          <p className="muted-sm">
            Adjust filters or widen your travel radius in <strong>Profile</strong>.
          </p>
        </div>
      ) : (
        <div className="cards-grid">
          {eligible.map(({ job, match, existing_engagement_status }) => {
            const queued = isQueuedForJob(job.id);
            return (
              <article key={job.id} className="card job-card">
                <div className="job-card-top">
                  <div>
                    <div className="row-gap-sm">
                      <span className="sector-tag">{job.sector.replace("_", " ")}</span>
                      {job.employer_verified && (
                        <span className="verified-tag">
                          <ShieldCheck size={13} /> Verified
                        </span>
                      )}
                    </div>
                    <h3>{job.title}</h3>
                    <p className="muted-sm">
                      {job.employer_org || job.employer_name} ({job.employer_type})
                    </p>
                  </div>

                  <div className="wage-badge">
                    <IndianRupee size={16} />
                    <span>{job.daily_wage}</span>
                    <small>/day</small>
                  </div>
                </div>

                <div className="key-cues">
                  <span>
                    <MapPin size={15} /> {job.locality.name} •{" "}
                    <strong>{match.distance_km} km</strong>
                  </span>
                  <span>
                    <Calendar size={15} /> {job.work_date} ({job.duration_days}d)
                  </span>
                  <span>
                    <Clock size={15} /> {job.hours_per_day} hrs •{" "}
                    {job.shift.replace("_", " ")}
                  </span>
                </div>

                <div className="skill-badges">
                  {job.required_skills.map((sk) => (
                    <span
                      key={sk.skill_id}
                      className={`skill-badge ${sk.is_mandatory ? "mandatory" : ""}`}
                    >
                      <SkillIcon iconKey={sk.icon_key} size={14} />
                      {sk.name}
                      {sk.is_mandatory ? " *" : " (opt)"}
                    </span>
                  ))}
                </div>

                <ScoreBreakdown
                  match={match}
                  onExpand={() =>
                    api
                      .logInteraction({
                        context: "daily_wage",
                        entity_type: "job",
                        entity_id: job.id,
                        action: "click",
                      })
                      .catch(() => {})
                  }
                />

                <div className="card-actions">
                  {queued ? (
                    <span className="status-pill status-pending">
                      <WifiOff size={14} /> PENDING SYNC (OFFLINE)
                    </span>
                  ) : existing_engagement_status ? (
                    <span className={`status-pill status-${existing_engagement_status}`}>
                      <CheckCircle2 size={15} />{" "}
                      {existing_engagement_status.toUpperCase()}
                    </span>
                  ) : (
                    <div className="apply-row">
                      {job.wage_negotiable && (
                        <input
                          type="number"
                          className="wage-input"
                          placeholder={`₹${job.daily_wage}`}
                          value={proposedWages[job.id] ?? ""}
                          onChange={(e) =>
                            setProposedWages({
                              ...proposedWages,
                              [job.id]: e.target.value,
                            })
                          }
                          aria-label="Counter wage offer"
                        />
                      )}
                      <button
                        type="button"
                        className="btn-primary"
                        disabled={applyingJobId === job.id}
                        onClick={() => handleApply(job)}
                      >
                        {applyingJobId === job.id ? "Applying..." : "Apply Now"}
                      </button>
                    </div>
                  )}

                  <button
                    type="button"
                    className="btn-ghost-sm"
                    onClick={() =>
                      onOpenReport({ type: "job", id: job.id, label: job.title })
                    }
                  >
                    <Flag size={14} /> Report
                  </button>
                </div>
              </article>
            );
          })}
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
              ? `Hide ${excluded.length} filtered-out jobs`
              : `Show ${excluded.length} jobs filtered out by eligibility checks`}
          </button>

          {showExcluded && (
            <div className="excluded-list">
              {excluded.map(({ job, match }) => (
                <div key={job.id} className="excluded-item">
                  <div>
                    <strong>{job.title}</strong> • ₹{job.daily_wage}/day •{" "}
                    {job.locality.name} ({match.distance_km} km)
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
