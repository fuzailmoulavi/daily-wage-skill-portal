import { Award, MapPin, Save, ShieldCheck } from "lucide-react";
import { useEffect, useState } from "react";
import { api } from "../api/client";
import { SkillIcon } from "./SkillIcon";

const WEEKDAYS = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"];

/**
 * Low-friction Worker Profile editor for availability, skills, travel radius, and wage.
 */
export function WorkerProfileView({
  workerData,
  taxonomy,
  localities,
  onSaved,
  onToast,
}) {
  const [form, setForm] = useState(null);
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    if (!workerData) return;
    setForm({
      locality_id: workerData.locality.id,
      availability_status: workerData.availability_status,
      expected_daily_wage: workerData.expected_daily_wage,
      wage_negotiable: workerData.wage_negotiable,
      travel_radius_km: workerData.travel_radius_km,
      shift_preference: workerData.shift_preference,
      experience_years: workerData.experience_years,
      available_weekdays: workerData.available_weekdays || [],
      bio_note: workerData.bio_note || "",
      skill_ids: workerData.skills.map((s) => s.skill_id),
    });
  }, [workerData]);

  if (!workerData || !form) return null;

  const toggleSkill = (skillId) => {
    setForm((prev) => {
      const exists = prev.skill_ids.includes(skillId);
      const next = exists
        ? prev.skill_ids.filter((id) => id !== skillId)
        : [...prev.skill_ids, skillId];
      return { ...prev, skill_ids: next };
    });
  };

  const toggleDay = (day) => {
    setForm((prev) => {
      const exists = prev.available_weekdays.includes(day);
      const next = exists
        ? prev.available_weekdays.filter((d) => d !== day)
        : [...prev.available_weekdays, day];
      return { ...prev, available_weekdays: next };
    });
  };

  const handleSave = async (e) => {
    e.preventDefault();
    if (form.skill_ids.length === 0) {
      onToast("Select at least one skill.", true);
      return;
    }
    setSaving(true);
    try {
      await api.updateWorker(workerData.worker_id, {
        locality_id: Number(form.locality_id),
        availability_status: form.availability_status,
        expected_daily_wage: Number(form.expected_daily_wage),
        wage_negotiable: form.wage_negotiable,
        travel_radius_km: Number(form.travel_radius_km),
        shift_preference: form.shift_preference,
        experience_years: Number(form.experience_years),
        available_weekdays: form.available_weekdays,
        bio_note: form.bio_note,
        skills: form.skill_ids.map((id, idx) => ({
          skill_id: id,
          is_primary: idx === 0,
          years_in_skill: Number(form.experience_years),
        })),
      });
      onToast("Worker profile & matching preferences updated!");
      await onSaved();
    } catch (err) {
      onToast(err.message, true);
    } finally {
      setSaving(false);
    }
  };

  return (
    <form className="stack-lg" onSubmit={handleSave}>
      <div className="card profile-banner">
        <div>
          <div className="row-gap-sm">
            <h2>{workerData.name}</h2>
            {workerData.is_verified && (
              <span className="verified-tag">
                <ShieldCheck size={14} /> Verified
              </span>
            )}
          </div>
          <p className="muted-sm">
            <MapPin size={14} /> {workerData.locality.name} • Phone:{" "}
            <strong>{workerData.phone || workerData.masked_phone}</strong> (hidden until accepted)
          </p>
        </div>
        <div className="reputation-pill">
          <Award size={16} />
          <span>
            {workerData.completed_jobs_count} jobs •{" "}
            {workerData.avg_rating ? `${workerData.avg_rating}★` : "New"}
          </span>
        </div>
      </div>

      <div className="card form-stack">
        <span className="field-label">Today&apos;s Work Availability</span>
        <div className="segmented-tabs">
          {[
            { value: "available", label: "Available" },
            { value: "busy", label: "Busy" },
            { value: "on_leave", label: "On Leave" },
          ].map((opt) => (
            <button
              key={opt.value}
              type="button"
              className={form.availability_status === opt.value ? "active" : ""}
              onClick={() =>
                setForm({ ...form, availability_status: opt.value })
              }
            >
              {opt.label}
            </button>
          ))}
        </div>

        <div className="form-grid-2">
          <label>
            Approximate Locality
            <select
              value={form.locality_id}
              onChange={(e) => setForm({ ...form, locality_id: e.target.value })}
            >
              {localities.map((loc) => (
                <option key={loc.id} value={loc.id}>
                  {loc.name}
                </option>
              ))}
            </select>
          </label>

          <label>
            Expected Daily Wage (INR)
            <input
              type="number"
              min={200}
              max={5000}
              step={50}
              value={form.expected_daily_wage}
              onChange={(e) =>
                setForm({ ...form, expected_daily_wage: e.target.value })
              }
            />
          </label>

          <label>
            Travel Radius: <strong>{form.travel_radius_km} km</strong>
            <input
              type="range"
              min={2}
              max={25}
              value={form.travel_radius_km}
              onChange={(e) =>
                setForm({ ...form, travel_radius_km: e.target.value })
              }
            />
          </label>

          <label>
            Preferred Shift
            <select
              value={form.shift_preference}
              onChange={(e) =>
                setForm({ ...form, shift_preference: e.target.value })
              }
            >
              <option value="full_day">Full Day</option>
              <option value="morning">Morning</option>
              <option value="afternoon">Afternoon</option>
              <option value="flexible">Flexible</option>
            </select>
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
          <span>Wage is negotiable for nearby or multi-day jobs</span>
        </label>

        <div>
          <span className="field-label">Available Weekdays</span>
          <div className="weekday-row">
            {WEEKDAYS.map((day) => (
              <button
                key={day}
                type="button"
                className={`day-pill ${
                  form.available_weekdays.includes(day) ? "selected" : ""
                }`}
                onClick={() => toggleDay(day)}
              >
                {day.toUpperCase()}
              </button>
            ))}
          </div>
        </div>

        <div>
          <span className="field-label">
            My Skills (tap to toggle — first is Primary)
          </span>
          <div className="skill-chip-grid">
            {taxonomy.skills.map((skill) => {
              const selected = form.skill_ids.includes(skill.id);
              const isPrimary = form.skill_ids[0] === skill.id;
              return (
                <button
                  key={skill.id}
                  type="button"
                  className={`skill-chip ${selected ? "selected" : ""}`}
                  onClick={() => toggleSkill(skill.id)}
                >
                  <SkillIcon iconKey={skill.icon_key} size={15} />
                  <span>
                    {skill.name}
                    {isPrimary ? " ★" : ""}
                  </span>
                </button>
              );
            })}
          </div>
        </div>

        <label>
          Short Work Note
          <input
            value={form.bio_note}
            onChange={(e) => setForm({ ...form, bio_note: e.target.value })}
            placeholder="Tools owned or work specialties..."
          />
        </label>

        <button type="submit" className="btn-primary" disabled={saving}>
          <Save size={16} /> {saving ? "Saving..." : "Save & Refresh Job Matches"}
        </button>
      </div>
    </form>
  );
}
