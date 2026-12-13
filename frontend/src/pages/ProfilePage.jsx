import React, { useEffect, useState } from "react";
import { Plus, Save, Trash2 } from "lucide-react";
import { api } from "../services/api";
import { useAuth } from "../hooks/useAuth";
import { Link } from "react-router-dom";

export default function ProfilePage() {
  const { user } = useAuth();
  const [form, setForm] = useState({
    headline: "",
    education: "",
    graduation_year: 2026,
    years_of_experience: 0,
    current_location: "",
    resume_summary: "",
    github_url: "",
    linkedin_url: "",
    portfolio_url: "",
    skills: [],
  });
  const [newSkill, setNewSkill] = useState("");
  const [newProficiency, setNewProficiency] = useState("intermediate");
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [msg, setMsg] = useState("");
  const [err, setErr] = useState("");

  useEffect(() => {
    if (!user) {
      setLoading(false);
      return;
    }
    api
      .getProfile()
      .then((data) => {
        setForm({
          headline: data.headline || "",
          education: data.education || "",
          graduation_year: data.graduation_year || 2026,
          years_of_experience: data.years_of_experience || 0,
          current_location: data.current_location || "",
          resume_summary: data.resume_summary || "",
          github_url: data.github_url || "",
          linkedin_url: data.linkedin_url || "",
          portfolio_url: data.portfolio_url || "",
          skills: (data.skills || []).map((s) => ({
            skill_name: s.skill_name,
            proficiency: s.proficiency,
            years_used: s.years_used,
          })),
        });
      })
      .catch((e) => setErr(e.message))
      .finally(() => setLoading(false));
  }, [user]);

  if (!user) {
    return (
      <div className="card empty-state">
        <h3>Sign in required</h3>
        <p>Please sign in to manage your candidate profile and technical skills.</p>
        <Link to="/auth" className="btn btn-primary">Sign In / Register</Link>
      </div>
    );
  }

  const addSkill = () => {
    const trimmed = newSkill.trim();
    if (!trimmed) return;
    if (form.skills.some((s) => s.skill_name.toLowerCase() === trimmed.toLowerCase())) return;
    setForm((prev) => ({
      ...prev,
      skills: [...prev.skills, { skill_name: trimmed, proficiency: newProficiency, years_used: 1 }],
    }));
    setNewSkill("");
  };

  const removeSkill = (idx) => {
    setForm((prev) => ({
      ...prev,
      skills: prev.skills.filter((_, i) => i !== idx),
    }));
  };

  const handleSave = async (e) => {
    e.preventDefault();
    setSaving(true);
    setErr("");
    setMsg("");
    try {
      await api.updateProfile({
        ...form,
        graduation_year: form.graduation_year ? Number(form.graduation_year) : null,
        years_of_experience: Number(form.years_of_experience || 0),
      });
      setMsg("Candidate profile and skills saved successfully.");
    } catch (e) {
      setErr(e.message);
    } finally {
      setSaving(false);
    }
  };

  if (loading) return <div className="card">Loading candidate profile...</div>;

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: "20px" }}>
      <div>
        <h1 style={{ margin: 0 }}>Candidate Profile</h1>
        <p style={{ margin: "4px 0 0", color: "var(--text-muted)" }}>
          Your background and technical skills power personalized recommendations and skill-gap explanations.
        </p>
      </div>

      {err && <div className="alert alert-error">{err}</div>}
      {msg && <div className="alert alert-success">{msg}</div>}

      <form onSubmit={handleSave} className="card" style={{ display: "flex", flexDirection: "column", gap: "16px" }}>
        <div className="grid-2">
          <div>
            <label className="field-label">Professional Headline</label>
            <input
              className="input"
              placeholder="CS New Grad | Python, FastAPI & AI Agents"
              value={form.headline}
              onChange={(e) => setForm({ ...form, headline: e.target.value })}
            />
          </div>
          <div>
            <label className="field-label">Current Location</label>
            <input
              className="input"
              placeholder="San Francisco, CA"
              value={form.current_location}
              onChange={(e) => setForm({ ...form, current_location: e.target.value })}
            />
          </div>
          <div>
            <label className="field-label">Education</label>
            <input
              className="input"
              placeholder="B.S. Computer Science"
              value={form.education}
              onChange={(e) => setForm({ ...form, education: e.target.value })}
            />
          </div>
          <div className="grid-2">
            <div>
              <label className="field-label">Graduation Year</label>
              <input
                className="input"
                type="number"
                value={form.graduation_year}
                onChange={(e) => setForm({ ...form, graduation_year: e.target.value })}
              />
            </div>
            <div>
              <label className="field-label">Years of Experience</label>
              <input
                className="input"
                type="number"
                min={0}
                value={form.years_of_experience}
                onChange={(e) => setForm({ ...form, years_of_experience: e.target.value })}
              />
            </div>
          </div>
        </div>

        <div>
          <label className="field-label">Resume / Experience Summary</label>
          <textarea
            className="textarea"
            rows={4}
            placeholder="Summarize your engineering projects, internships, and technical focus..."
            value={form.resume_summary}
            onChange={(e) => setForm({ ...form, resume_summary: e.target.value })}
          />
        </div>

        <div className="grid-3">
          <div>
            <label className="field-label">GitHub URL</label>
            <input
              className="input"
              placeholder="https://github.com/username"
              value={form.github_url}
              onChange={(e) => setForm({ ...form, github_url: e.target.value })}
            />
          </div>
          <div>
            <label className="field-label">LinkedIn URL</label>
            <input
              className="input"
              placeholder="https://linkedin.com/in/username"
              value={form.linkedin_url}
              onChange={(e) => setForm({ ...form, linkedin_url: e.target.value })}
            />
          </div>
          <div>
            <label className="field-label">Portfolio URL</label>
            <input
              className="input"
              placeholder="https://portfolio.dev"
              value={form.portfolio_url}
              onChange={(e) => setForm({ ...form, portfolio_url: e.target.value })}
            />
          </div>
        </div>

        <div style={{ borderTop: "1px solid var(--border)", paddingTop: "16px" }}>
          <label className="field-label">Technical Skills</label>
          <div style={{ display: "flex", gap: "8px", marginBottom: "12px", flexWrap: "wrap" }}>
            <input
              className="input"
              style={{ maxWidth: "240px" }}
              placeholder="Add skill (e.g. Python, pgvector)"
              value={newSkill}
              onChange={(e) => setNewSkill(e.target.value)}
              onKeyDown={(e) => e.key === "Enter" && (e.preventDefault(), addSkill())}
            />
            <select
              className="select"
              style={{ maxWidth: "170px" }}
              value={newProficiency}
              onChange={(e) => setNewProficiency(e.target.value)}
            >
              <option value="beginner">Beginner</option>
              <option value="intermediate">Intermediate</option>
              <option value="advanced">Advanced</option>
              <option value="expert">Expert</option>
            </select>
            <button type="button" className="btn btn-secondary" onClick={addSkill}>
              <Plus size={15} /> Add Skill
            </button>
          </div>

          <div style={{ display: "flex", flexWrap: "wrap", gap: "8px" }}>
            {form.skills.length === 0 ? (
              <span style={{ color: "var(--text-muted)", fontSize: "0.88rem" }}>
                No skills added yet.
              </span>
            ) : (
              form.skills.map((s, idx) => (
                <span key={`${s.skill_name}-${idx}`} className="badge badge-primary" style={{ gap: "6px", padding: "6px 10px" }}>
                  {s.skill_name} ({s.proficiency})
                  <button
                    type="button"
                    onClick={() => removeSkill(idx)}
                    style={{ border: "none", background: "transparent", cursor: "pointer", padding: 0, color: "inherit" }}
                    aria-label="Remove skill"
                  >
                    <Trash2 size={13} />
                  </button>
                </span>
              ))
            )}
          </div>
        </div>

        <div>
          <button className="btn btn-primary" type="submit" disabled={saving}>
            <Save size={16} /> {saving ? "Saving..." : "Save Profile"}
          </button>
        </div>
      </form>
    </div>
  );
}
