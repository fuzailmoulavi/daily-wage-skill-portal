import { Briefcase, HardHat, MapPin, Plus, X } from "lucide-react";
import { useState } from "react";
import { api } from "../api/client";
import { SkillIcon } from "./SkillIcon";

const WEEKDAYS = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"];

/**
 * Modal allowing instant demo role/profile switching or registering a new worker/employer.
 */
export function RoleSwitcherModal({
  isOpen,
  onClose,
  demoProfiles,
  activeAccount,
  onSelectAccount,
  taxonomy,
  localities,
  onProfileCreated,
}) {
  const [mode, setMode] = useState("switch"); // switch | register_worker | register_employer
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");

  const [workerForm, setWorkerForm] = useState({
    name: "",
    phone: "+91-98450-",
    locality_id: localities[0]?.id || 1,
    experience_years: 2,
    expected_daily_wage: 750,
    wage_negotiable: true,
    travel_radius_km: 10,
    shift_preference: "full_day",
    available_weekdays: ["mon", "tue", "wed", "thu", "fri", "sat"],
    skill_ids: taxonomy.skills[0] ? [taxonomy.skills[0].id] : [],
    bio_note: "",
  });

  const [employerForm, setEmployerForm] = useState({
    name: "",
    phone: "+91-98450-",
    locality_id: localities[0]?.id || 1,
    employer_type: "household",
    organization_name: "",
  });

  if (!isOpen) return null;

  const toggleWorkerSkill = (skillId) => {
    setWorkerForm((prev) => {
      const exists = prev.skill_ids.includes(skillId);
      const next = exists
        ? prev.skill_ids.filter((id) => id !== skillId)
        : [...prev.skill_ids, skillId];
      return { ...prev, skill_ids: next };
    });
  };

  const toggleWeekday = (day) => {
    setWorkerForm((prev) => {
      const exists = prev.available_weekdays.includes(day);
      const next = exists
        ? prev.available_weekdays.filter((d) => d !== day)
        : [...prev.available_weekdays, day];
      return { ...prev, available_weekdays: next };
    });
  };

  const handleCreateWorker = async (e) => {
    e.preventDefault();
    setError("");
    if (workerForm.skill_ids.length === 0) {
      setError("Please tap at least one skill.");
      return;
    }
    setSubmitting(true);
    try {
      const created = await api.createWorker({
        name: workerForm.name,
        phone: workerForm.phone,
        locality_id: Number(workerForm.locality_id),
        experience_years: Number(workerForm.experience_years),
        expected_daily_wage: Number(workerForm.expected_daily_wage),
        wage_negotiable: workerForm.wage_negotiable,
        travel_radius_km: Number(workerForm.travel_radius_km),
        availability_status: "available",
        shift_preference: workerForm.shift_preference,
        available_weekdays:
          workerForm.available_weekdays.length > 0
            ? workerForm.available_weekdays
            : ["mon", "tue", "wed", "thu", "fri"],
        bio_note: workerForm.bio_note || null,
        skills: workerForm.skill_ids.map((skillId, idx) => ({
          skill_id: skillId,
          is_primary: idx === 0,
          years_in_skill: Number(workerForm.experience_years),
        })),
      });
      await onProfileCreated({
        role: "worker",
        profile_id: created.worker_id,
        user_id: created.user_id,
        name: created.name,
      });
      setMode("switch");
      onClose();
    } catch (err) {
      setError(err.message);
    } finally {
      setSubmitting(false);
    }
  };

  const handleCreateEmployer = async (e) => {
    e.preventDefault();
    setError("");
    setSubmitting(true);
    try {
      const created = await api.createEmployer({
        name: employerForm.name,
        phone: employerForm.phone,
        locality_id: Number(employerForm.locality_id),
        employer_type: employerForm.employer_type,
        organization_name: employerForm.organization_name || null,
      });
      await onProfileCreated({
        role: "employer",
        profile_id: created.employer_id,
        user_id: created.user_id,
        name: created.name,
      });
      setMode("switch");
      onClose();
    } catch (err) {
      setError(err.message);
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="modal-backdrop" role="dialog" aria-modal="true">
      <div className="modal-card modal-lg">
        <div className="modal-header">
          <div>
            <h2>Switch Role or Register</h2>
            <p className="muted-sm">
              Instant demo mode — switch between Workers and Employers anytime
            </p>
          </div>
          <button type="button" className="icon-btn" onClick={onClose} aria-label="Close">
            <X size={20} />
          </button>
        </div>

        <div className="segmented-tabs">
          <button
            type="button"
            className={mode === "switch" ? "active" : ""}
            onClick={() => {
              setError("");
              setMode("switch");
            }}
          >
            Demo Profiles
          </button>
          <button
            type="button"
            className={mode === "register_worker" ? "active" : ""}
            onClick={() => {
              setError("");
              setMode("register_worker");
            }}
          >
            <Plus size={14} /> New Worker
          </button>
          <button
            type="button"
            className={mode === "register_employer" ? "active" : ""}
            onClick={() => {
              setError("");
              setMode("register_employer");
            }}
          >
            <Plus size={14} /> New Employer
          </button>
        </div>

        {error && <div className="alert-error">{error}</div>}

        {mode === "switch" && (
          <div className="switcher-columns">
            <div>
              <h3 className="group-heading">
                <HardHat size={16} /> Workers ({demoProfiles.workers.length})
              </h3>
              <div className="profile-list">
                {demoProfiles.workers.map((item) => {
                  const selected =
                    activeAccount?.role === "worker" &&
                    activeAccount?.profile_id === item.profile_id;
                  return (
                    <button
                      key={`w-${item.profile_id}`}
                      type="button"
                      className={`profile-choice ${selected ? "selected" : ""}`}
                      onClick={() => {
                        onSelectAccount({
                          role: "worker",
                          profile_id: item.profile_id,
                          user_id: item.user_id,
                          name: item.name,
                        });
                        onClose();
                      }}
                    >
                      <div className="profile-choice-title">{item.name}</div>
                      <div className="profile-choice-sub">{item.subtitle}</div>
                      <div className="profile-choice-loc">
                        <MapPin size={12} /> {item.locality_name}
                      </div>
                    </button>
                  );
                })}
              </div>
            </div>

            <div>
              <h3 className="group-heading">
                <Briefcase size={16} /> Employers ({demoProfiles.employers.length})
              </h3>
              <div className="profile-list">
                {demoProfiles.employers.map((item) => {
                  const selected =
                    activeAccount?.role === "employer" &&
                    activeAccount?.profile_id === item.profile_id;
                  return (
                    <button
                      key={`e-${item.profile_id}`}
                      type="button"
                      className={`profile-choice ${selected ? "selected" : ""}`}
                      onClick={() => {
                        onSelectAccount({
                          role: "employer",
                          profile_id: item.profile_id,
                          user_id: item.user_id,
                          name: item.name,
                        });
                        onClose();
                      }}
                    >
                      <div className="profile-choice-title">{item.name}</div>
                      <div className="profile-choice-sub">{item.subtitle}</div>
                      <div className="profile-choice-loc">
                        <MapPin size={12} /> {item.locality_name}
                      </div>
                    </button>
                  );
                })}
              </div>
            </div>
          </div>
        )}

        {mode === "register_worker" && (
          <form className="form-stack" onSubmit={handleCreateWorker}>
            <div className="form-grid-2">
              <label>
                Full Name *
                <input
                  required
                  value={workerForm.name}
                  onChange={(e) =>
                    setWorkerForm({ ...workerForm, name: e.target.value })
                  }
                  placeholder="e.g. Sameer Naik"
                />
              </label>
              <label>
                Phone (Private until accepted) *
                <input
                  required
                  value={workerForm.phone}
                  onChange={(e) =>
                    setWorkerForm({ ...workerForm, phone: e.target.value })
                  }
                />
              </label>
              <label>
                Approximate Area *
                <select
                  value={workerForm.locality_id}
                  onChange={(e) =>
                    setWorkerForm({ ...workerForm, locality_id: e.target.value })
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
                Expected Daily Wage (INR) *
                <input
                  type="number"
                  min={200}
                  max={5000}
                  step={50}
                  required
                  value={workerForm.expected_daily_wage}
                  onChange={(e) =>
                    setWorkerForm({
                      ...workerForm,
                      expected_daily_wage: e.target.value,
                    })
                  }
                />
              </label>
              <label>
                Years of Experience
                <input
                  type="number"
                  min={0}
                  max={50}
                  step={0.5}
                  value={workerForm.experience_years}
                  onChange={(e) =>
                    setWorkerForm({
                      ...workerForm,
                      experience_years: e.target.value,
                    })
                  }
                />
              </label>
              <label>
                Travel Radius ({workerForm.travel_radius_km} km)
                <input
                  type="range"
                  min={2}
                  max={25}
                  value={workerForm.travel_radius_km}
                  onChange={(e) =>
                    setWorkerForm({
                      ...workerForm,
                      travel_radius_km: e.target.value,
                    })
                  }
                />
              </label>
            </div>

            <div>
              <span className="field-label">Select Skills (first selected = Primary) *</span>
              <div className="skill-chip-grid">
                {taxonomy.skills.map((skill) => {
                  const selected = workerForm.skill_ids.includes(skill.id);
                  return (
                    <button
                      key={skill.id}
                      type="button"
                      className={`skill-chip ${selected ? "selected" : ""}`}
                      onClick={() => toggleWorkerSkill(skill.id)}
                    >
                      <SkillIcon iconKey={skill.icon_key} size={15} />
                      <span>{skill.name}</span>
                    </button>
                  );
                })}
              </div>
            </div>

            <div>
              <span className="field-label">Available Days</span>
              <div className="weekday-row">
                {WEEKDAYS.map((day) => (
                  <button
                    key={day}
                    type="button"
                    className={`day-pill ${
                      workerForm.available_weekdays.includes(day) ? "selected" : ""
                    }`}
                    onClick={() => toggleWeekday(day)}
                  >
                    {day.toUpperCase()}
                  </button>
                ))}
              </div>
            </div>

            <button type="submit" className="btn-primary" disabled={submitting}>
              {submitting ? "Creating..." : "Create Worker Profile"}
            </button>
          </form>
        )}

        {mode === "register_employer" && (
          <form className="form-stack" onSubmit={handleCreateEmployer}>
            <div className="form-grid-2">
              <label>
                Your Name *
                <input
                  required
                  value={employerForm.name}
                  onChange={(e) =>
                    setEmployerForm({ ...employerForm, name: e.target.value })
                  }
                  placeholder="e.g. Rajesh Bhat"
                />
              </label>
              <label>
                Phone (Private until accepted) *
                <input
                  required
                  value={employerForm.phone}
                  onChange={(e) =>
                    setEmployerForm({ ...employerForm, phone: e.target.value })
                  }
                />
              </label>
              <label>
                Employer Type *
                <select
                  value={employerForm.employer_type}
                  onChange={(e) =>
                    setEmployerForm({
                      ...employerForm,
                      employer_type: e.target.value,
                    })
                  }
                >
                  <option value="household">Household</option>
                  <option value="contractor">Contractor</option>
                  <option value="business">Shop / Business</option>
                  <option value="farm">Farm / Plantation</option>
                </select>
              </label>
              <label>
                Approximate Area *
                <select
                  value={employerForm.locality_id}
                  onChange={(e) =>
                    setEmployerForm({
                      ...employerForm,
                      locality_id: e.target.value,
                    })
                  }
                >
                  {localities.map((loc) => (
                    <option key={loc.id} value={loc.id}>
                      {loc.name}
                    </option>
                  ))}
                </select>
              </label>
            </div>
            <label>
              Organization / Residence Label
              <input
                value={employerForm.organization_name}
                onChange={(e) =>
                  setEmployerForm({
                    ...employerForm,
                    organization_name: e.target.value,
                  })
                }
                placeholder="e.g. Bhat Residence or Coastal Builders"
              />
            </label>
            <button type="submit" className="btn-primary" disabled={submitting}>
              {submitting ? "Creating..." : "Create Employer Profile"}
            </button>
          </form>
        )}
      </div>
    </div>
  );
}
