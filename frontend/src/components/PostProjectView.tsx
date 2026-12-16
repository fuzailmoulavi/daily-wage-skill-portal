import { PlusCircle } from "lucide-react";
import { FormEvent, useEffect, useState } from "react";
import { api } from "../api/client";
import type { ClientProfile, Locality, Taxonomy } from "../types";
import { clearDraft, loadDraft, saveDraft } from "../utils/offline";

const DRAFT_KEY = "lw_post_project_draft_v1";

interface Props {
  clientData: ClientProfile | null;
  taxonomy: Taxonomy;
  localities: Locality[];
  onProjectCreated: (projectId: number) => Promise<void>;
  onToast: (msg: string, isError?: boolean) => void;
}

export default function PostProjectView({
  clientData,
  taxonomy,
  localities,
  onProjectCreated,
  onToast,
}: Props) {
  const initialDraft = loadDraft(DRAFT_KEY, {
    title: "",
    specialization:
      taxonomy.professional_specializations[0]?.slug || "architect",
    scope_summary: "",
    budget_min: 60000,
    budget_max: 110000,
    start_date: "2026-12-24",
    duration_weeks: 6,
    locality_id: clientData?.locality?.id || localities[0]?.id || 1,
    required_qualifications: ["B.Arch"],
    required_licenses: ["COA Registered"],
  });

  const [form, setForm] = useState(initialDraft);
  const [submitting, setSubmitting] = useState(false);

  useEffect(() => {
    saveDraft(DRAFT_KEY, form);
  }, [form]);

  const toggleItem = (arr: string[], val: string) =>
    arr.includes(val) ? arr.filter((x) => x !== val) : [...arr, val];

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    setSubmitting(true);
    try {
      const created = await api.createProject({
        title: form.title,
        specialization: form.specialization,
        scope_summary: form.scope_summary,
        budget_min: Number(form.budget_min),
        budget_max: Number(form.budget_max),
        start_date: form.start_date,
        duration_weeks: Number(form.duration_weeks),
        locality_id: Number(form.locality_id),
        required_qualifications: form.required_qualifications,
        required_licenses: form.required_licenses,
      });
      clearDraft(DRAFT_KEY);
      onToast(`Project "${created.title}" created! Matching professionals notified.`);
      await onProjectCreated(created.id);
    } catch (err) {
      onToast(err instanceof Error ? err.message : "Failed to create project", true);
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <form className="card form-stack" onSubmit={handleSubmit}>
      <div className="section-header">
        <h2>Create a Professional Project</h2>
        <span className="tag-soft">Draft auto-saved offline</span>
      </div>

      <label>
        Project Title *
        <input
          required
          value={form.title}
          onChange={(e) => setForm({ ...form, title: e.target.value })}
          placeholder="e.g. 2-Storey Residential House Plan & Structural Supervision"
        />
      </label>

      <div className="form-grid-2">
        <label>
          Primary Specialization Needed
          <select
            value={form.specialization}
            onChange={(e) =>
              setForm({ ...form, specialization: e.target.value })
            }
          >
            {taxonomy.professional_specializations.map((sp) => (
              <option key={sp.slug} value={sp.slug}>
                {sp.name}
              </option>
            ))}
          </select>
        </label>

        <label>
          Project Site Locality
          <select
            value={form.locality_id}
            onChange={(e) =>
              setForm({ ...form, locality_id: Number(e.target.value) })
            }
          >
            {localities.map((loc) => (
              <option key={loc.id} value={loc.id}>
                {loc.name}
              </option>
            ))}
          </select>
        </label>

        <label>
          Minimum Budget (INR)
          <input
            type="number"
            min={5000}
            step={5000}
            required
            value={form.budget_min}
            onChange={(e) =>
              setForm({ ...form, budget_min: Number(e.target.value) })
            }
          />
        </label>

        <label>
          Maximum Budget Ceiling (INR)
          <input
            type="number"
            min={5000}
            step={5000}
            required
            value={form.budget_max}
            onChange={(e) =>
              setForm({ ...form, budget_max: Number(e.target.value) })
            }
          />
        </label>

        <label>
          Target Start Date
          <input
            type="date"
            required
            value={form.start_date}
            onChange={(e) => setForm({ ...form, start_date: e.target.value })}
          />
        </label>

        <label>
          Estimated Duration (Weeks)
          <input
            type="number"
            min={1}
            max={156}
            value={form.duration_weeks}
            onChange={(e) =>
              setForm({ ...form, duration_weeks: Number(e.target.value) })
            }
          />
        </label>
      </div>

      <div>
        <span className="field-label">Mandatory Qualifications (Hard Eligibility)</span>
        <div className="skill-chip-grid">
          {taxonomy.standard_qualifications.map((q) => (
            <button
              key={q}
              type="button"
              className={`mini-chip ${
                form.required_qualifications.includes(q) ? "active" : ""
              }`}
              onClick={() =>
                setForm({
                  ...form,
                  required_qualifications: toggleItem(
                    form.required_qualifications,
                    q
                  ),
                })
              }
            >
              {q}
            </button>
          ))}
        </div>
      </div>

      <div>
        <span className="field-label">Mandatory Licenses / Registrations</span>
        <div className="skill-chip-grid">
          {taxonomy.standard_licenses.map((lic) => (
            <button
              key={lic}
              type="button"
              className={`mini-chip ${
                form.required_licenses.includes(lic) ? "active" : ""
              }`}
              onClick={() =>
                setForm({
                  ...form,
                  required_licenses: toggleItem(form.required_licenses, lic),
                })
              }
            >
              {lic}
            </button>
          ))}
        </div>
      </div>

      <label>
        Scope Summary *
        <textarea
          required
          rows={3}
          value={form.scope_summary}
          onChange={(e) => setForm({ ...form, scope_summary: e.target.value })}
          placeholder="Describe deliverables, floor area, approvals, or structural audits needed..."
        />
      </label>

      <button type="submit" className="btn-primary" disabled={submitting}>
        <PlusCircle size={16} />{" "}
        {submitting
          ? "Creating & Ranking Professionals..."
          : "Create Project & Find Professionals"}
      </button>
    </form>
  );
}
