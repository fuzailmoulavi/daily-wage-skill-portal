import {
  Briefcase,
  Building2,
  Compass,
  HardHat,
  KeyRound,
  MapPin,
  Plus,
  X,
} from "lucide-react";
import { FormEvent, useState } from "react";
import { api } from "../api/client";
import type {
  AccountSummary,
  AuthTokenResponse,
  DemoProfiles,
  Locality,
  RoleType,
  Taxonomy,
} from "../types";
import { SkillIcon } from "./SkillIcon";

interface Props {
  isOpen: boolean;
  onClose: () => void;
  demoProfiles: DemoProfiles;
  activeAccount: AccountSummary | null;
  onAuthenticated: (auth: AuthTokenResponse) => Promise<void>;
  taxonomy: Taxonomy;
  localities: Locality[];
}

export function RoleSwitcherModal({
  isOpen,
  onClose,
  demoProfiles,
  activeAccount,
  onAuthenticated,
  taxonomy,
  localities,
}: Props) {
  const [mode, setMode] = useState<"demo" | "login" | "register">("demo");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");

  const [loginForm, setLoginForm] = useState({
    login_identifier: "worker_abdul",
    password: "1234",
  });

  const [regRole, setRegRole] = useState<RoleType>("worker");
  const [regForm, setRegForm] = useState({
    login_identifier: "",
    password: "",
    full_name: "",
    phone: "+91-98450-",
    locality_id: localities[0]?.id || 1,
    experience_years: 2,
    expected_daily_wage: 750,
    travel_radius_km: 10,
    skill_ids: taxonomy.skills[0] ? [taxonomy.skills[0].id] : [],
    employer_type: "household",
    client_type: "homeowner",
    organization_name: "",
    specialization: "architect",
    qualifications: ["B.Arch"],
    licenses: ["COA Registered"],
    expected_fee: 75000,
    bio_note: "",
  });

  if (!isOpen) return null;

  const handleDemoPick = async (accountId: number) => {
    setError("");
    setSubmitting(true);
    try {
      const auth = await api.demoLogin(accountId);
      await onAuthenticated(auth);
      onClose();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Demo login failed");
    } finally {
      setSubmitting(false);
    }
  };

  const handleLogin = async (e: FormEvent) => {
    e.preventDefault();
    setError("");
    setSubmitting(true);
    try {
      const auth = await api.login(loginForm.login_identifier, loginForm.password);
      await onAuthenticated(auth);
      onClose();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Login failed");
    } finally {
      setSubmitting(false);
    }
  };

  const handleRegister = async (e: FormEvent) => {
    e.preventDefault();
    setError("");
    setSubmitting(true);
    try {
      const auth = await api.register({
        role: regRole,
        login_identifier: regForm.login_identifier,
        password: regForm.password,
        full_name: regForm.full_name,
        phone: regForm.phone,
        locality_id: Number(regForm.locality_id),
        experience_years: Number(regForm.experience_years),
        expected_daily_wage: Number(regForm.expected_daily_wage),
        travel_radius_km: Number(regForm.travel_radius_km),
        skill_ids: regForm.skill_ids,
        employer_type: regForm.employer_type,
        client_type: regForm.client_type,
        organization_name: regForm.organization_name || null,
        specialization: regForm.specialization,
        qualifications: regForm.qualifications,
        licenses: regForm.licenses,
        expected_fee: Number(regForm.expected_fee),
        bio_note: regForm.bio_note || null,
      });
      await onAuthenticated(auth);
      setMode("demo");
      onClose();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Registration failed");
    } finally {
      setSubmitting(false);
    }
  };

  const toggleItem = <T,>(arr: T[], val: T): T[] =>
    arr.includes(val) ? arr.filter((x) => x !== val) : [...arr, val];

  const roleGroups = [
    {
      title: `Workers (${demoProfiles.workers.length})`,
      icon: HardHat,
      items: demoProfiles.workers,
    },
    {
      title: `Employers (${demoProfiles.employers.length})`,
      icon: Briefcase,
      items: demoProfiles.employers,
    },
    {
      title: `Clients / Owners (${demoProfiles.clients.length})`,
      icon: Building2,
      items: demoProfiles.clients,
    },
    {
      title: `Professionals (${demoProfiles.professionals.length})`,
      icon: Compass,
      items: demoProfiles.professionals,
    },
  ];

  return (
    <div className="modal-backdrop" role="dialog" aria-modal="true">
      <div className="modal-card modal-lg">
        <div className="modal-header">
          <div>
            <h2>Account Access &amp; 4-Role Switcher</h2>
            <p className="muted-sm">
              Each role has isolated JWT credentials &amp; permissions (Demo PIN: <code>1234</code>)
            </p>
          </div>
          <button type="button" className="icon-btn" onClick={onClose} aria-label="Close">
            <X size={20} />
          </button>
        </div>

        <div className="segmented-tabs">
          <button
            type="button"
            className={mode === "demo" ? "active" : ""}
            onClick={() => {
              setError("");
              setMode("demo");
            }}
          >
            4-Role Demo Switcher
          </button>
          <button
            type="button"
            className={mode === "login" ? "active" : ""}
            onClick={() => {
              setError("");
              setMode("login");
            }}
          >
            <KeyRound size={14} /> Sign In
          </button>
          <button
            type="button"
            className={mode === "register" ? "active" : ""}
            onClick={() => {
              setError("");
              setMode("register");
            }}
          >
            <Plus size={14} /> Register Role Account
          </button>
        </div>

        {error && <div className="alert-error">{error}</div>}

        {mode === "demo" && (
          <div className="switcher-columns">
            {roleGroups.map((group) => {
              const Icon = group.icon;
              return (
                <div key={group.title}>
                  <h3 className="group-heading">
                    <Icon size={16} /> {group.title}
                  </h3>
                  <div className="profile-list">
                    {group.items.map((item) => {
                      const selected = activeAccount?.account_id === item.account_id;
                      return (
                        <button
                          key={item.account_id}
                          type="button"
                          disabled={submitting}
                          className={`profile-choice ${selected ? "selected" : ""}`}
                          onClick={() => handleDemoPick(item.account_id)}
                        >
                          <div className="profile-choice-title">{item.name}</div>
                          <div className="profile-choice-sub">
                            {item.subtitle} • @{item.login_identifier}
                          </div>
                          <div className="profile-choice-loc">
                            <MapPin size={12} /> {item.locality_name}
                          </div>
                        </button>
                      );
                    })}
                  </div>
                </div>
              );
            })}
          </div>
        )}

        {mode === "login" && (
          <form className="form-stack" onSubmit={handleLogin}>
            <div className="form-grid-2">
              <label>
                Role Login ID *
                <input
                  required
                  value={loginForm.login_identifier}
                  onChange={(e) =>
                    setLoginForm({ ...loginForm, login_identifier: e.target.value })
                  }
                  placeholder="e.g. worker_abdul, emp_kareem, client_tariq, prof_ayesha"
                />
              </label>
              <label>
                Password / PIN *
                <input
                  type="password"
                  required
                  value={loginForm.password}
                  onChange={(e) =>
                    setLoginForm({ ...loginForm, password: e.target.value })
                  }
                />
              </label>
            </div>
            <button type="submit" className="btn-primary" disabled={submitting}>
              {submitting ? "Signing in..." : "Sign In with JWT"}
            </button>
          </form>
        )}

        {mode === "register" && (
          <form className="form-stack" onSubmit={handleRegister}>
            <div className="segmented-tabs-4">
              {(["worker", "employer", "client", "professional"] as RoleType[]).map(
                (r) => (
                  <button
                    key={r}
                    type="button"
                    className={regRole === r ? "active" : ""}
                    onClick={() => setRegRole(r)}
                  >
                    {r.toUpperCase()}
                  </button>
                )
              )}
            </div>

            <div className="form-grid-2">
              <label>
                Unique Login ID (for this role) *
                <input
                  required
                  minLength={3}
                  value={regForm.login_identifier}
                  onChange={(e) =>
                    setRegForm({ ...regForm, login_identifier: e.target.value })
                  }
                  placeholder={`e.g. sameer_${regRole}`}
                />
              </label>
              <label>
                Password / PIN (min 4 chars) *
                <input
                  type="password"
                  required
                  minLength={4}
                  value={regForm.password}
                  onChange={(e) =>
                    setRegForm({ ...regForm, password: e.target.value })
                  }
                />
              </label>
              <label>
                Full Name *
                <input
                  required
                  value={regForm.full_name}
                  onChange={(e) =>
                    setRegForm({ ...regForm, full_name: e.target.value })
                  }
                />
              </label>
              <label>
                Phone *
                <input
                  required
                  value={regForm.phone}
                  onChange={(e) =>
                    setRegForm({ ...regForm, phone: e.target.value })
                  }
                />
              </label>
              <label>
                Approximate Area *
                <select
                  value={regForm.locality_id}
                  onChange={(e) =>
                    setRegForm({
                      ...regForm,
                      locality_id: Number(e.target.value),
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

              {regRole === "worker" && (
                <>
                  <label>
                    Expected Daily Wage (INR)
                    <input
                      type="number"
                      min={200}
                      max={10000}
                      value={regForm.expected_daily_wage}
                      onChange={(e) =>
                        setRegForm({
                          ...regForm,
                          expected_daily_wage: Number(e.target.value),
                        })
                      }
                    />
                  </label>
                </>
              )}

              {(regRole === "employer" || regRole === "client") && (
                <label>
                  Organization / Residence Name
                  <input
                    value={regForm.organization_name}
                    onChange={(e) =>
                      setRegForm({
                        ...regForm,
                        organization_name: e.target.value,
                      })
                    }
                  />
                </label>
              )}

              {regRole === "professional" && (
                <>
                  <label>
                    Primary Specialization
                    <select
                      value={regForm.specialization}
                      onChange={(e) =>
                        setRegForm({ ...regForm, specialization: e.target.value })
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
                    Expected Project Fee (INR)
                    <input
                      type="number"
                      min={5000}
                      step={1000}
                      value={regForm.expected_fee}
                      onChange={(e) =>
                        setRegForm({
                          ...regForm,
                          expected_fee: Number(e.target.value),
                        })
                      }
                    />
                  </label>
                </>
              )}
            </div>

            {regRole === "worker" && (
              <div>
                <span className="field-label">Select Skills (first = primary)</span>
                <div className="skill-chip-grid">
                  {taxonomy.skills.map((skill) => (
                    <button
                      key={skill.id}
                      type="button"
                      className={`skill-chip ${
                        regForm.skill_ids.includes(skill.id) ? "selected" : ""
                      }`}
                      onClick={() =>
                        setRegForm({
                          ...regForm,
                          skill_ids: toggleItem(regForm.skill_ids, skill.id),
                        })
                      }
                    >
                      <SkillIcon iconKey={skill.icon_key} size={14} />
                      <span>{skill.name}</span>
                    </button>
                  ))}
                </div>
              </div>
            )}

            {regRole === "professional" && (
              <div className="form-grid-2">
                <div>
                  <span className="field-label">Qualifications</span>
                  <div className="skill-chip-grid">
                    {taxonomy.standard_qualifications.map((q) => (
                      <button
                        key={q}
                        type="button"
                        className={`mini-chip ${
                          regForm.qualifications.includes(q) ? "active" : ""
                        }`}
                        onClick={() =>
                          setRegForm({
                            ...regForm,
                            qualifications: toggleItem(regForm.qualifications, q),
                          })
                        }
                      >
                        {q}
                      </button>
                    ))}
                  </div>
                </div>
                <div>
                  <span className="field-label">Licenses</span>
                  <div className="skill-chip-grid">
                    {taxonomy.standard_licenses.map((lic) => (
                      <button
                        key={lic}
                        type="button"
                        className={`mini-chip ${
                          regForm.licenses.includes(lic) ? "active" : ""
                        }`}
                        onClick={() =>
                          setRegForm({
                            ...regForm,
                            licenses: toggleItem(regForm.licenses, lic),
                          })
                        }
                      >
                        {lic}
                      </button>
                    ))}
                  </div>
                </div>
              </div>
            )}

            <button type="submit" className="btn-primary" disabled={submitting}>
              {submitting
                ? "Creating Role Account..."
                : `Register Separate ${regRole.toUpperCase()} Account`}
            </button>
          </form>
        )}
      </div>
    </div>
  );
}
