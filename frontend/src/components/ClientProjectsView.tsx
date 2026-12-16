import {
  Award,
  Calendar,
  CheckCircle2,
  Clock,
  Flag,
  FolderKanban,
  IndianRupee,
  MapPin,
  Phone,
  Send,
  ShieldCheck,
  Sliders,
} from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { api } from "../api/client";
import type {
  ProfessionalProfile,
  Project,
  ProjectRecommendationsResponse,
} from "../types";
import type { ReportTarget } from "./ReportModal";
import { ScoreBreakdown } from "./ScoreBreakdown";
import { SkeletonCards } from "./SkeletonCards";

interface Props {
  clientProjects: Project[];
  selectedProjectId: number | null;
  onSelectProjectId: (id: number) => void;
  onOpenPreferences: () => void;
  prefVersion: number;
  onRefreshAll: () => Promise<void>;
  onOpenReport: (target: ReportTarget) => void;
  onGoToPostProject: () => void;
  onToast: (msg: string, isError?: boolean) => void;
}

export default function ClientProjectsView({
  clientProjects,
  selectedProjectId,
  onSelectProjectId,
  onOpenPreferences,
  prefVersion,
  onRefreshAll,
  onOpenReport,
  onGoToPostProject,
  onToast,
}: Props) {
  const [recs, setRecs] = useState<ProjectRecommendationsResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [invitingProfId, setInvitingProfId] = useState<number | null>(null);
  const [showExcluded, setShowExcluded] = useState(false);

  const activeProjectId = selectedProjectId || clientProjects[0]?.id || null;

  const loadRecommendations = useCallback(
    async (projectId: number | null) => {
      if (!projectId) {
        setRecs(null);
        return;
      }
      setLoading(true);
      try {
        const data = await api.getProjectRecommendations(projectId);
        setRecs(data);
      } catch (err) {
        onToast(err instanceof Error ? err.message : "Failed to load", true);
      } finally {
        setLoading(false);
      }
    },
    [onToast]
  );

  useEffect(() => {
    loadRecommendations(activeProjectId);
  }, [activeProjectId, prefVersion, loadRecommendations]);

  const handleInvite = async (prof: ProfessionalProfile) => {
    if (!recs?.project) return;
    setInvitingProfId(prof.professional_id);
    try {
      await api.createEngagement({
        opportunity_type: "project",
        project_id: recs.project.id,
        professional_id: prof.professional_id,
        proposed_amount: Math.min(prof.expected_fee, recs.project.budget_max),
        message: `Invited for "${recs.project.title}" (budget ₹${recs.project.budget_min.toLocaleString()}–₹${recs.project.budget_max.toLocaleString()}).`,
      });
      onToast(`Project invitation sent to ${prof.name}!`);
      await loadRecommendations(recs.project.id);
      await onRefreshAll();
    } catch (err) {
      onToast(err instanceof Error ? err.message : "Invite failed", true);
    } finally {
      setInvitingProfId(null);
    }
  };

  if (clientProjects.length === 0) {
    return (
      <div className="card empty-card">
        <h2>No projects created yet</h2>
        <p className="muted-sm">
          Create a project with scope, budget, and required licenses to find matching architects, engineers, and contractors.
        </p>
        <button type="button" className="btn-primary" onClick={onGoToPostProject}>
          Create Project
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
          <h2>Your Projects ({clientProjects.length})</h2>
          <div className="row-gap-sm">
            <button
              type="button"
              className="btn-ghost-sm"
              onClick={onOpenPreferences}
            >
              <Sliders size={14} /> Personalize Weights
            </button>
            <button
              type="button"
              className="btn-ghost-sm"
              onClick={onGoToPostProject}
            >
              + New Project
            </button>
          </div>
        </div>

        <div className="job-selector-row">
          {clientProjects.map((proj) => (
            <button
              key={proj.id}
              type="button"
              className={`job-tab-btn ${activeProjectId === proj.id ? "active" : ""}`}
              onClick={() => onSelectProjectId(proj.id)}
            >
              <div className="job-tab-title">{proj.title}</div>
              <div className="job-tab-meta">
                <span>₹{proj.budget_max.toLocaleString()}</span>
                <span>•</span>
                <span>{proj.specialization.replace("_", " ")}</span>
                <span className={`status-dot status-${proj.status}`}>
                  {proj.status}
                </span>
              </div>
            </button>
          ))}
        </div>
      </div>

      {recs?.project && (
        <div className="card">
          <div className="job-summary-strip">
            <div>
              <h3>{recs.project.title}</h3>
              <p className="muted-sm">{recs.project.scope_summary}</p>
            </div>
            <span className={`status-pill status-${recs.project.status}`}>
              {recs.project.status.toUpperCase()}
            </span>
          </div>
          <div className="key-cues">
            <span>
              <IndianRupee size={14} /> Budget: ₹{recs.project.budget_min.toLocaleString()}–₹
              {recs.project.budget_max.toLocaleString()}
            </span>
            <span>
              <MapPin size={14} /> {recs.project.locality.name}
            </span>
            <span>
              <Calendar size={14} /> Start: {recs.project.start_date}
            </span>
            <span>
              <Clock size={14} /> {recs.project.duration_weeks} weeks
            </span>
          </div>
          <div className="skill-badges">
            {recs.project.required_qualifications.map((q) => (
              <span key={q} className="skill-badge mandatory">
                Req Degree: {q}
              </span>
            ))}
            {recs.project.required_licenses.map((lic) => (
              <span key={lic} className="skill-badge mandatory">
                Req License: {lic}
              </span>
            ))}
          </div>
        </div>
      )}

      <div className="section-header">
        <h2>Ranked Eligible Professionals ({eligible.length})</h2>
        <span className="muted-sm">
          Mandatory licenses &amp; qualifications checked first
        </span>
      </div>

      {loading ? (
        <SkeletonCards count={2} />
      ) : eligible.length === 0 ? (
        <div className="card empty-card">
          <p>No professionals meet all mandatory credentials and budget rules.</p>
        </div>
      ) : (
        <div className="cards-grid">
          {eligible.map(({ professional, match, existing_engagement_status }, idx) => (
            <article key={professional.professional_id} className="card worker-card">
              <div className="job-card-top">
                <div>
                  <div className="row-gap-sm">
                    <span className="rank-badge">#{idx + 1}</span>
                    {professional.is_verified && (
                      <span className="verified-tag">
                        <ShieldCheck size={13} /> Verified
                      </span>
                    )}
                    <span className="tag-soft">
                      <Award size={12} /> {professional.completed_projects_count} projects
                      {professional.avg_rating ? ` (${professional.avg_rating}★)` : ""}
                    </span>
                  </div>
                  <h3>{professional.name}</h3>
                  <p className="muted-sm">
                    <MapPin size={13} /> {professional.locality.name} •{" "}
                    <strong>{match.distance_km} km</strong> •{" "}
                    {professional.experience_years} yrs exp
                  </p>
                </div>

                <div className="wage-badge">
                  <span>₹{professional.expected_fee.toLocaleString()}</span>
                </div>
              </div>

              <div className="skill-badges">
                <span className="skill-badge mandatory">
                  {professional.specialization.replace("_", " ")} ★
                </span>
                {professional.qualifications.map((q) => (
                  <span key={q} className="skill-badge">
                    {q}
                  </span>
                ))}
                {professional.licenses.map((lic) => (
                  <span key={lic} className="verified-tag">
                    {lic}
                  </span>
                ))}
              </div>

              {professional.portfolio_items.length > 0 && (
                <div className="portfolio-mini">
                  <strong>
                    <FolderKanban size={14} /> Portfolio ({professional.portfolio_items.length}):
                  </strong>{" "}
                  <span>
                    {professional.portfolio_items[0].title} (
                    {professional.portfolio_items[0].completion_year})
                  </span>
                </div>
              )}

              <ScoreBreakdown
                match={match}
                defaultOpen={idx === 0}
                onExpand={() =>
                  api
                    .logInteraction({
                      context: "professional_project",
                      entity_type: "professional",
                      entity_id: professional.professional_id,
                      action: "click",
                    })
                    .catch(() => {})
                }
              />

              <div className="card-actions">
                {professional.phone ? (
                  <a href={`tel:${professional.phone}`} className="btn-success-link">
                    <Phone size={15} /> {professional.phone}
                  </a>
                ) : (
                  <span className="muted-sm">
                    Phone: {professional.masked_phone} (unlocks on accept)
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
                        recs?.project?.status !== "open" ||
                        invitingProfId === professional.professional_id
                      }
                      onClick={() => handleInvite(professional)}
                    >
                      <Send size={14} />{" "}
                      {invitingProfId === professional.professional_id
                        ? "Inviting..."
                        : "Invite"}
                    </button>
                  )}

                  <button
                    type="button"
                    className="btn-ghost-sm"
                    onClick={() =>
                      onOpenReport({
                        type: "account",
                        id: professional.account_id,
                        label: professional.name,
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
              ? `Hide ${excluded.length} excluded professionals`
              : `Show ${excluded.length} professionals excluded by mandatory qualifications/licenses`}
          </button>

          {showExcluded && (
            <div className="excluded-list">
              {excluded.map(({ professional, match }) => (
                <div key={professional.professional_id} className="excluded-item">
                  <div>
                    <strong>{professional.name}</strong> (
                    {professional.specialization.replace("_", " ")})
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
