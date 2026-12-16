import { PlusCircle } from "lucide-react";
import { FormEvent, useEffect, useState } from "react";
import { api } from "../api/client";
import type { EmployerProfile, Locality, Skill, Taxonomy } from "../types";
import { clearDraft, loadDraft, saveDraft } from "../utils/offline";
import { SkillIcon } from "./SkillIcon";

const DRAFT_KEY = "lw_post_job_draft_v1";

interface Props {
  employerData: EmployerProfile | null;
  taxonomy: Taxonomy;
  localities: Locality[];
  onJobCreated: (jobId: number) => Promise<void>;
  onToast: (msg: string, isError?: boolean) => void;
}

export function PostJobView({
  employerData,
  taxonomy,
  localities,
  onJobCreated,
  onToast,
}: Props) {
  const defaultSkill = taxonomy.skills[0];
  const initialDraft = loadDraft(DRAFT_KEY, {
    title: "",
    sector: taxonomy.sectors[0]?.slug || "construction",
    locality_id: employerData?.locality?.id || localities[0]?.id || 1,
    daily_wage: defaultSkill?.typical_wage_min || 800,
    wage_negotiable: true,
    work_date: "2026-12-18",
    duration_days: 1,
    shift: "full_day",
    start_time: "08:30",
    hours_per_day: 8,
    workers_needed: 1,
    description: "",
    selected_skills: defaultSkill
      ? [{ skill_id: defaultSkill.id, is_mandatory: true }]
      : ([] as { skill_id: number; is_mandatory: boolean }[]),
  });

  const [form, setForm] = useState(initialDraft);
  const [submitting, setSubmitting] = useState(false);

  useEffect(() => {
    saveDraft(DRAFT_KEY, form);
  }, [form]);

  const toggleSkill = (skill: Skill) => {
    setForm((prev) => {
      const existing = prev.selected_skills.find(
        (s) => s.skill_id === skill.id
      );
      const next = existing
        ? prev.selected_skills.filter((s) => s.skill_id !== skill.id)
        : [...prev.selected_skills, { skill_id: skill.id, is_mandatory: true }];
      return { ...prev, selected_skills: next, sector: skill.sector };
    });
  };

  const toggleMandatory = (skillId: number) => {
    setForm((prev) => ({
      ...prev,
      selected_skills: prev.selected_skills.map((s) =>
        s.skill_id === skillId ? { ...s, is_mandatory: !s.is_mandatory } : s
      ),
    }));
  };

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    if (form.selected_skills.length === 0) {
      onToast("Please select at least one required skill.", true);
      return;
    }
    setSubmitting(true);
    try {
      const created = await api.createJob({
        title: form.title,
        sector: form.sector,
        description: form.description || null,
        daily_wage: Number(form.daily_wage),
        wage_negotiable: form.wage_negotiable,
        work_date: form.work_date,
        duration_days: Number(form.duration_days),
        shift: form.shift,
        start_time: form.start_time,
        hours_per_day: Number(form.hours_per_day),
        workers_needed: Number(form.workers_needed),
        locality_id: Number(form.locality_id),
        skills: form.selected_skills,
      });
      clearDraft(DRAFT_KEY);
      onToast(`Job "${created.title}" posted! Top matching workers notified.`);
      await onJobCreated(created.id);
    } catch (err) {
      onToast(err instanceof Error ? err.message : "Post job failed", true);
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <form className="card form-stack" onSubmit={handleSubmit}>
      <div className="section-header">
        <h2>Post a Local Daily-Wage Job</h2>
        <span className="tag-soft">Draft auto-saved offline</span>
      </div>

      <label>
        Job Title *
        <input
          required
          value={form.title}
          onChange={(e) => setForm({ ...form, title: e.target.value })}
          placeholder="e.g. Exterior Wall Painting for 2 Rooms"
        />
      </label>

      <div>
        <span className="field-label">Required Skills *</span>
        <div className="skill-chip-grid">
          {taxonomy.skills.map((skill) => {
            const match = form.selected_skills.find(
              (s) => s.skill_id === skill.id
            );
            return (
              <div key={skill.id} className="skill-select-wrap">
                <button
                  type="button"
                  className={`skill-chip ${match ? "selected" : ""}`}
                  onClick={() => toggleSkill(skill)}
                >
                  <SkillIcon iconKey={skill.icon_key} size={15} />
                  <span>{skill.name}</span>
                </button>
                {match && (
                  <button
                    type="button"
                    className={`mini-req-toggle ${
                      match.is_mandatory ? "req" : "opt"
                    }`}
                    onClick={() => toggleMandatory(skill.id)}
                  >
                    {match.is_mandatory ? "Mandatory" : "Optional"}
                  </button>
                )}
              </div>
            );
          })}
        </div>
      </div>

      <div className="form-grid-2">
        <label>
          Sector
          <select
            value={form.sector}
            onChange={(e) => setForm({ ...form, sector: e.target.value })}
          >
            {taxonomy.sectors.map((sec) => (
              <option key={sec.slug} value={sec.slug}>
                {sec.name}
              </option>
            ))}
          </select>
        </label>

        <label>
          Work Location (Approximate Area)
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
          Daily Wage (INR / day) *
          <input
            type="number"
            min={200}
            max={10000}
            step={50}
            required
            value={form.daily_wage}
            onChange={(e) =>
              setForm({ ...form, daily_wage: Number(e.target.value) })
            }
          />
        </label>

        <label>
          Work Date *
          <input
            type="date"
            required
            value={form.work_date}
            onChange={(e) => setForm({ ...form, work_date: e.target.value })}
          />
        </label>

        <label>
          Shift
          <select
            value={form.shift}
            onChange={(e) => setForm({ ...form, shift: e.target.value })}
          >
            <option value="full_day">Full Day</option>
            <option value="morning">Morning</option>
            <option value="afternoon">Afternoon</option>
            <option value="flexible">Flexible</option>
          </select>
        </label>

        <label>
          Hours / Day
          <input
            type="number"
            min={1}
            max={14}
            step={0.5}
            value={form.hours_per_day}
            onChange={(e) =>
              setForm({ ...form, hours_per_day: Number(e.target.value) })
            }
          />
        </label>

        <label>
          Duration (Days)
          <input
            type="number"
            min={1}
            max={30}
            value={form.duration_days}
            onChange={(e) =>
              setForm({ ...form, duration_days: Number(e.target.value) })
            }
          />
        </label>

        <label>
          Workers Needed
          <input
            type="number"
            min={1}
            max={20}
            value={form.workers_needed}
            onChange={(e) =>
              setForm({ ...form, workers_needed: Number(e.target.value) })
            }
          />
        </label>
      </div>

      <label className="checkbox-inline">
        <input
          type="checkbox"
          checked={form.wage_negotiable}
          onChange={(e) =>
            setForm({ ...form, wage_negotiable: e.target.checked })
          }
        />
        <span>Daily wage is open to fair negotiation</span>
      </label>

      <label>
        Short Work Notes (optional)
        <textarea
          rows={2}
          value={form.description}
          onChange={(e) => setForm({ ...form, description: e.target.value })}
          placeholder="Tools provided, site access, or meal notes..."
        />
      </label>

      <button type="submit" className="btn-primary" disabled={submitting}>
        <PlusCircle size={16} />{" "}
        {submitting ? "Posting & Finding Matches..." : "Post Job & Find Workers"}
      </button>
    </form>
  );
}
