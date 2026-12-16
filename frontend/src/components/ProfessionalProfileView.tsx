import {
  Award,
  FileCheck2,
  FolderPlus,
  MapPin,
  Save,
  ShieldCheck,
  Trash2,
} from "lucide-react";
import { FormEvent, useEffect, useState } from "react";
import { api } from "../api/client";
import type {
  Locality,
  ProfessionalProfile,
  Taxonomy,
  UserDocument,
} from "../types";

interface Props {
  professionalData: ProfessionalProfile | null;
  taxonomy: Taxonomy;
  localities: Locality[];
  onSaved: () => Promise<void>;
  onToast: (msg: string, isError?: boolean) => void;
}

export default function ProfessionalProfileView({
  professionalData,
  taxonomy,
  localities,
  onSaved,
  onToast,
}: Props) {
  const [form, setForm] = useState<{
    locality_id: number;
    specialization: string;
    qualifications: string[];
    licenses: string[];
    experience_years: number;
    expected_fee: number;
    travel_radius_km: number;
    availability_status: "available" | "busy" | "on_leave";
    bio_note: string;
  } | null>(null);
  const [saving, setSaving] = useState(false);

  const [portForm, setPortForm] = useState({
    title: "",
    category: "architect",
    location_name: "Bhatkal",
    completion_year: 2026,
    project_value_inr: 2500000,
    summary: "",
  });

  const [docs, setDocs] = useState<UserDocument[]>([]);
  const [docForm, setDocForm] = useState({
    doc_type: "license",
    title: "COA / Structural License",
    reference_number: "",
  });

  useEffect(() => {
    if (!professionalData) return;
    setForm({
      locality_id: professionalData.locality.id,
      specialization: professionalData.specialization,
      qualifications: professionalData.qualifications,
      licenses: professionalData.licenses,
      experience_years: professionalData.experience_years,
      expected_fee: professionalData.expected_fee,
      travel_radius_km: professionalData.travel_radius_km,
      availability_status: professionalData.availability_status,
      bio_note: professionalData.bio_note || "",
    });
    setPortForm((prev) => ({
      ...prev,
      category: professionalData.specialization,
    }));
    api.listDocuments().then(setDocs).catch(() => {});
  }, [professionalData]);

  if (!professionalData || !form) return null;

  const toggleArr = (arr: string[], val: string) =>
    arr.includes(val) ? arr.filter((x) => x !== val) : [...arr, val];

  const handleSaveProfile = async (e: FormEvent) => {
    e.preventDefault();
    setSaving(true);
    try {
      await api.updateProfessional(professionalData.professional_id, form);
      onToast("Credentials & professional preferences saved!");
      await onSaved();
    } catch (err) {
      onToast(err instanceof Error ? err.message : "Update failed", true);
    } finally {
      setSaving(false);
    }
  };

  const handleAddPortfolio = async (e: FormEvent) => {
    e.preventDefault();
    try {
      await api.addPortfolioItem(professionalData.professional_id, {
        ...portForm,
        completion_year: Number(portForm.completion_year),
        project_value_inr: Number(portForm.project_value_inr),
      });
      setPortForm({
        ...portForm,
        title: "",
        summary: "",
      });
      onToast("Portfolio project added!");
      await onSaved();
    } catch (err) {
      onToast(err instanceof Error ? err.message : "Add failed", true);
    }
  };

  const handleDeletePortfolio = async (itemId: number) => {
    try {
      await api.deletePortfolioItem(professionalData.professional_id, itemId);
      onToast("Portfolio item removed.");
      await onSaved();
    } catch (err) {
      onToast(err instanceof Error ? err.message : "Delete failed", true);
    }
  };

  const handleAddDoc = async (e: FormEvent) => {
    e.preventDefault();
    try {
      const created = await api.submitDocument(docForm);
      setDocs((prev) => [created, ...prev]);
      setDocForm({ ...docForm, reference_number: "" });
      onToast("License document verified!");
      await onSaved();
    } catch (err) {
      onToast(err instanceof Error ? err.message : "Failed", true);
    }
  };

  return (
    <div className="stack-lg">
      <div className="card profile-banner">
        <div>
          <div className="row-gap-sm">
            <h2>{professionalData.name}</h2>
            {professionalData.is_verified && (
              <span className="verified-tag">
                <ShieldCheck size={14} /> Verified
              </span>
            )}
          </div>
          <p className="muted-sm">
            <MapPin size={14} /> {professionalData.locality.name} • Phone:{" "}
            <strong>{professionalData.phone || professionalData.masked_phone}</strong>
          </p>
        </div>
        <div className="reputation-pill">
          <Award size={16} />
          <span>
            {professionalData.completed_projects_count} projects •{" "}
            {professionalData.avg_rating ? `${professionalData.avg_rating}★` : "New"}
          </span>
        </div>
      </div>

      <form className="card form-stack" onSubmit={handleSaveProfile}>
        <h3>Qualifications, Licenses &amp; Fee</h3>
        <div className="segmented-tabs">
          {(["available", "busy", "on_leave"] as const).map((val) => (
            <button
              key={val}
              type="button"
              className={form.availability_status === val ? "active" : ""}
              onClick={() => setForm({ ...form, availability_status: val })}
            >
              {val.replace("_", " ").toUpperCase()}
            </button>
          ))}
        </div>

        <div className="form-grid-2">
          <label>
            Primary Specialization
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
            Base Locality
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
            Expected Project Fee (INR)
            <input
              type="number"
              min={5000}
              step={1000}
              value={form.expected_fee}
              onChange={(e) =>
                setForm({ ...form, expected_fee: Number(e.target.value) })
              }
            />
          </label>
          <label>
            Travel Radius ({form.travel_radius_km} km)
            <input
              type="range"
              min={5}
              max={60}
              value={form.travel_radius_km}
              onChange={(e) =>
                setForm({ ...form, travel_radius_km: Number(e.target.value) })
              }
            />
          </label>
        </div>

        <div>
          <span className="field-label">Qualifications</span>
          <div className="skill-chip-grid">
            {taxonomy.standard_qualifications.map((q) => (
              <button
                key={q}
                type="button"
                className={`mini-chip ${
                  form.qualifications.includes(q) ? "active" : ""
                }`}
                onClick={() =>
                  setForm({
                    ...form,
                    qualifications: toggleArr(form.qualifications, q),
                  })
                }
              >
                {q}
              </button>
            ))}
          </div>
        </div>

        <div>
          <span className="field-label">Active Licenses</span>
          <div className="skill-chip-grid">
            {taxonomy.standard_licenses.map((lic) => (
              <button
                key={lic}
                type="button"
                className={`mini-chip ${
                  form.licenses.includes(lic) ? "active" : ""
                }`}
                onClick={() =>
                  setForm({
                    ...form,
                    licenses: toggleArr(form.licenses, lic),
                  })
                }
              >
                {lic}
              </button>
            ))}
          </div>
        </div>

        <button type="submit" className="btn-primary" disabled={saving}>
          <Save size={16} /> {saving ? "Saving..." : "Save Professional Profile"}
        </button>
      </form>

      <div className="card form-stack">
        <h3>Portfolio Showcase ({professionalData.portfolio_items.length})</h3>
        {professionalData.portfolio_items.map((item) => (
          <div key={item.id} className="excluded-item">
            <div className="section-header">
              <strong>
                {item.title} ({item.completion_year})
              </strong>
              <button
                type="button"
                className="btn-ghost-sm"
                onClick={() => handleDeletePortfolio(item.id)}
              >
                <Trash2 size={14} />
              </button>
            </div>
            <p className="muted-sm">
              {item.category.replace("_", " ")} • {item.location_name}
              {item.project_value_inr
                ? ` • Est. ₹${(item.project_value_inr / 100000).toFixed(1)}L`
                : ""}
            </p>
            <p className="muted-sm">{item.summary}</p>
          </div>
        ))}

        <form className="form-stack" onSubmit={handleAddPortfolio}>
          <strong>
            <FolderPlus size={15} /> Add Completed Project to Portfolio
          </strong>
          <div className="form-grid-2">
            <label>
              Project Title *
              <input
                required
                value={portForm.title}
                onChange={(e) =>
                  setPortForm({ ...portForm, title: e.target.value })
                }
              />
            </label>
            <label>
              Location *
              <input
                required
                value={portForm.location_name}
                onChange={(e) =>
                  setPortForm({ ...portForm, location_name: e.target.value })
                }
              />
            </label>
            <label>
              Completion Year
              <input
                type="number"
                value={portForm.completion_year}
                onChange={(e) =>
                  setPortForm({
                    ...portForm,
                    completion_year: Number(e.target.value),
                  })
                }
              />
            </label>
            <label>
              Project Value (INR)
              <input
                type="number"
                value={portForm.project_value_inr}
                onChange={(e) =>
                  setPortForm({
                    ...portForm,
                    project_value_inr: Number(e.target.value),
                  })
                }
              />
            </label>
          </div>
          <label>
            Summary *
            <input
              required
              value={portForm.summary}
              onChange={(e) =>
                setPortForm({ ...portForm, summary: e.target.value })
              }
              placeholder="Scope, square footage, or structural challenge solved..."
            />
          </label>
          <button type="submit" className="btn-ghost-sm">
            Add Portfolio Item
          </button>
        </form>
      </div>

      <form className="card form-stack" onSubmit={handleAddDoc}>
        <div className="row-gap-sm">
          <FileCheck2 size={18} />
          <h3>Verified Licenses &amp; Credentials</h3>
        </div>
        {docs.length > 0 && (
          <div className="skill-badges">
            {docs.map((d) => (
              <span key={d.id} className="verified-tag">
                <ShieldCheck size={13} /> {d.title} ({d.reference_number})
              </span>
            ))}
          </div>
        )}
        <div className="form-grid-2">
          <label>
            License Title
            <input
              required
              value={docForm.title}
              onChange={(e) => setDocForm({ ...docForm, title: e.target.value })}
            />
          </label>
          <label>
            Registration Number *
            <input
              required
              value={docForm.reference_number}
              onChange={(e) =>
                setDocForm({ ...docForm, reference_number: e.target.value })
              }
            />
          </label>
        </div>
        <button type="submit" className="btn-ghost-sm">
          Submit Credential for Verification
        </button>
      </form>
    </div>
  );
}
