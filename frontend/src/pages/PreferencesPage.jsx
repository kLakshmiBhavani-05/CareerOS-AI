import React, { useEffect, useState } from "react";
import { Save } from "lucide-react";
import { Link } from "react-router-dom";
import { api } from "../services/api";
import { useAuth } from "../hooks/useAuth";

export default function PreferencesPage() {
  const { user } = useAuth();
  const [rolesText, setRolesText] = useState("");
  const [locationsText, setLocationsText] = useState("");
  const [remotePreference, setRemotePreference] = useState("any");
  const [experienceLevel, setExperienceLevel] = useState("entry_level");
  const [minSalary, setMinSalary] = useState("");
  const [careerGoals, setCareerGoals] = useState("");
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
      .getPreferences()
      .then((data) => {
        setRolesText((data.preferred_roles || []).join(", "));
        setLocationsText((data.preferred_locations || []).join(", "));
        setRemotePreference(data.remote_preference || "any");
        setExperienceLevel(data.experience_level || "entry_level");
        setMinSalary(data.min_salary ? String(data.min_salary) : "");
        setCareerGoals(data.career_goals || "");
      })
      .catch((e) => setErr(e.message))
      .finally(() => setLoading(false));
  }, [user]);

  if (!user) {
    return (
      <div className="card empty-state">
        <h3>Sign in required</h3>
        <p>Please sign in to configure your career preferences.</p>
        <Link to="/auth" className="btn btn-primary">Sign In / Register</Link>
      </div>
    );
  }

  const handleSave = async (e) => {
    e.preventDefault();
    setSaving(true);
    setMsg("");
    setErr("");
    try {
      await api.updatePreferences({
        preferred_roles: rolesText.split(",").map((s) => s.trim()).filter(Boolean),
        preferred_locations: locationsText.split(",").map((s) => s.trim()).filter(Boolean),
        remote_preference: remotePreference,
        experience_level: experienceLevel,
        min_salary: minSalary ? Number(minSalary) : null,
        career_goals: careerGoals,
      });
      setMsg("Career preferences saved and synchronized.");
    } catch (e) {
      setErr(e.message);
    } finally {
      setSaving(false);
    }
  };

  if (loading) return <div className="card">Loading career preferences...</div>;

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: "20px" }}>
      <div>
        <h1 style={{ margin: 0 }}>Career Preferences</h1>
        <p style={{ margin: "4px 0 0", color: "var(--text-muted)" }}>
          Configure target roles, locations, compensation expectations, and long-term career goals.
        </p>
      </div>

      {err && <div className="alert alert-error">{err}</div>}
      {msg && <div className="alert alert-success">{msg}</div>}

      <form onSubmit={handleSave} className="card" style={{ display: "flex", flexDirection: "column", gap: "16px" }}>
        <div className="grid-2">
          <div>
            <label className="field-label">Preferred Roles (comma-separated)</label>
            <input
              className="input"
              placeholder="AI Software Engineer Intern, Backend Python Engineer"
              value={rolesText}
              onChange={(e) => setRolesText(e.target.value)}
            />
          </div>
          <div>
            <label className="field-label">Preferred Locations (comma-separated)</label>
            <input
              className="input"
              placeholder="San Francisco, Remote, New York"
              value={locationsText}
              onChange={(e) => setLocationsText(e.target.value)}
            />
          </div>
          <div>
            <label className="field-label">Remote Preference</label>
            <select className="select" value={remotePreference} onChange={(e) => setRemotePreference(e.target.value)}>
              <option value="any">Any</option>
              <option value="remote">Remote</option>
              <option value="hybrid">Hybrid</option>
              <option value="onsite">Onsite</option>
            </select>
          </div>
          <div>
            <label className="field-label">Target Experience Level</label>
            <select className="select" value={experienceLevel} onChange={(e) => setExperienceLevel(e.target.value)}>
              <option value="internship">Internship</option>
              <option value="entry_level">Entry Level / New Grad</option>
              <option value="mid_level">Mid Level</option>
              <option value="senior">Senior</option>
            </select>
          </div>
          <div>
            <label className="field-label">Minimum Annual Salary (USD)</label>
            <input
              className="input"
              type="number"
              min={0}
              placeholder="100000"
              value={minSalary}
              onChange={(e) => setMinSalary(e.target.value)}
            />
          </div>
        </div>

        <div>
          <label className="field-label">Career Goals</label>
          <textarea
            className="textarea"
            rows={3}
            placeholder="Describe what you want to learn and build in your next role..."
            value={careerGoals}
            onChange={(e) => setCareerGoals(e.target.value)}
          />
        </div>

        <div>
          <button className="btn btn-primary" type="submit" disabled={saving}>
            <Save size={16} /> {saving ? "Saving..." : "Save Preferences"}
          </button>
        </div>
      </form>
    </div>
  );
}
