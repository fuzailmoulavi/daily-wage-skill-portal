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
} from "lucide-react";
import { useState } from "react";
import { api } from "../api/client";
import type {
  ProfessionalProfile,
  ProfessionalRecommendationsResponse,
  Project,
  Taxonomy,
} from "../types";
import type { ReportTarget } from "./ReportModal";
import { ScoreBreakdown } from "./ScoreBreakdown";
import { SkillIcon } from "./SkillIcon";

interface Props {
  professionalData: ProfessionalProfile | null;
  recommendations: ProfessionalRecommendationsResponse | null;
  taxonomy: Taxonomy;
  specFilter: string;
  onSpecChange: (val: string) => void;
  searchQuery: string;
  onSearchChange: (val: string) => void;
  onOpenPreferences: () => void;
  onRefresh: () => Promise<void>;
  onOpenReport: (target: ReportTarget) => void;
  onToast: (msg: string, isError?: boolean) => void;
}

export default function ProfessionalProjectsView({
  professionalData,
  recommendations,
  taxonomy,
  specFilter,
  onSpecChange,
  searchQuery,
  onSearchChange,
  onOpenPreferences,
  onRefresh,
  onOpenReport,
  onToast,
}: Props) {
  const [applyingId, setApplyingId] = useState<number | null>(null);
  const [proposedFees, setProposedFees] = useState<Record<number, string>>({});
  const [showExcluded, setShowExcluded] = useState(false);

  if (!professionalData) return null;

  const eligible = recommendations?.eligible_matches || [];
  const excluded = recommendations?.excluded_projects || [];

  const handleApply = async (project: Project) => {
    setApplyingId(project.id);
    try {
      const fee = proposedFees[project.id];
      await api.createEngagement({
        opportunity_type: "project",
        project_id: project.id,
        proposed_amount: fee ? Number(fee) : professionalData.expected_fee,
        message: `Proposal from ${professionalData.name} (${professionalData.qualifications.join(", ")}).`,
      });
      onToast(`Applied to "${project.title}"!`);
      await onRefresh();
    } catch (err) {
      onToast(err instanceof Error ? err.message : "Apply failed", true);
    } finally {
      setApplyingId(null);
    }
  };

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
              placeholder="Search projects, scope, or locality..."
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
            className={`sector-pill ${specFilter === "" ? "active" : ""}`}
            onClick={() => onSpecChange("")}
          >
            All Disciplines
          </button>
          {taxonomy.professional_specializations.map((sp) => (
            <button
              key={sp.slug}
              type="button"
              className={`sector-pill ${specFilter === sp.slug ? "active" : ""}`}
              onClick={() => onSpecChange(sp.slug)}
            >
              <SkillIcon iconKey={sp.icon_key} size={15} />
              <span>{sp.name}</span>
            </button>
          ))}
        </div>
      </div>

      <div className="section-header">
        <h2>Matching Client Projects ({eligible.length})</h2>
        <span className="muted-sm">
          Filtered by your credentials ({professionalData.qualifications.join(", ") || "None"})
        </span>
      </div>

      {eligible.length === 0 ? (
        <div className="card empty-card">
          <p>No open projects currently match your qualifications, licenses, and travel range.</p>
        </div>
      ) : (
        <div className="cards-grid">
          {eligible.map(({ project, match, existing_engagement_status }) => (
            <article key={project.id} className="card job-card">
              <div className="job-card-top">
                <div>
                  <div className="row-gap-sm">
                    <span className="sector-tag">
                      {project.specialization.replace("_", " ")}
                    </span>
                    {project.client_verified && (
                      <span className="verified-tag">
                        <ShieldCheck size={13} /> Verified Client
                      </span>
                    )}
                  </div>
                  <h3>{project.title}</h3>
                  <p className="muted-sm">
                    {project.client_org || project.client_name} ({project.client_type})
                  </p>
                </div>

                <div className="wage-badge">
                  <IndianRupee size={15} />
                  <span>
                    {(project.budget_min / 1000).toFixed(0)}k–
                    {(project.budget_max / 1000).toFixed(0)}k
                  </span>
                </div>
              </div>

              <p className="muted-sm">{project.scope_summary}</p>

              <div className="key-cues">
                <span>
                  <MapPin size={15} /> {project.locality.name} •{" "}
                  <strong>{match.distance_km} km</strong>
                </span>
                <span>
                  <Calendar size={15} /> {project.start_date}
                </span>
                <span>
                  <Clock size={15} /> {project.duration_weeks} weeks
                </span>
              </div>

              <div className="skill-badges">
                {project.required_qualifications.map((q) => (
                  <span key={q} className="skill-badge mandatory">
                    {q}
                  </span>
                ))}
                {project.required_licenses.map((lic) => (
                  <span key={lic} className="verified-tag">
                    {lic}
                  </span>
                ))}
              </div>

              <ScoreBreakdown match={match} />

              <div className="card-actions">
                {existing_engagement_status ? (
                  <span className={`status-pill status-${existing_engagement_status}`}>
                    <CheckCircle2 size={15} />{" "}
                    {existing_engagement_status.toUpperCase()}
                  </span>
                ) : (
                  <div className="apply-row">
                    <input
                      type="number"
                      className="wage-input"
                      placeholder={`₹${professionalData.expected_fee}`}
                      value={proposedFees[project.id] ?? ""}
                      onChange={(e) =>
                        setProposedFees({
                          ...proposedFees,
                          [project.id]: e.target.value,
                        })
                      }
                    />
                    <button
                      type="button"
                      className="btn-primary"
                      disabled={applyingId === project.id}
                      onClick={() => handleApply(project)}
                    >
                      {applyingId === project.id ? "Sending..." : "Submit Proposal"}
                    </button>
                  </div>
                )}

                <button
                  type="button"
                  className="btn-ghost-sm"
                  onClick={() =>
                    onOpenReport({
                      type: "project",
                      id: project.id,
                      label: project.title,
                    })
                  }
                >
                  <Flag size={14} /> Report
                </button>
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
              ? `Hide ${excluded.length} ineligible projects`
              : `Show ${excluded.length} projects requiring other licenses or qualifications`}
          </button>

          {showExcluded && (
            <div className="excluded-list">
              {excluded.map(({ project, match }) => (
                <div key={project.id} className="excluded-item">
                  <div>
                    <strong>{project.title}</strong> • {project.locality.name}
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
