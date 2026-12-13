import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Bookmark, Trash2 } from "lucide-react";
import { api } from "../services/api";
import { useAuth } from "../hooks/useAuth";

export default function SavedJobsPage() {
  const { user } = useAuth();
  const [saved, setSaved] = useState([]);
  const [loading, setLoading] = useState(true);
  const [err, setErr] = useState("");

  const loadSaved = () => {
    setLoading(true);
    api
      .listSavedJobs()
      .then(setSaved)
      .catch((e) => setErr(e.message))
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    if (user) loadSaved();
    else setLoading(false);
  }, [user]);

  if (!user) {
    return (
      <div className="card empty-state">
        <h3>Sign in required</h3>
        <p>Sign in to view your saved opportunities.</p>
        <Link to="/auth" className="btn btn-primary">Sign In / Register</Link>
      </div>
    );
  }

  const handleRemove = async (id) => {
    try {
      await api.deleteSavedJob(id);
      loadSaved();
    } catch (e) {
      setErr(e.message);
    }
  };

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: "20px" }}>
      <div>
        <h1 style={{ margin: 0, display: "flex", alignItems: "center", gap: "8px" }}>
          <Bookmark size={22} color="var(--primary)" /> Saved Jobs
        </h1>
        <p style={{ margin: "4px 0 0", color: "var(--text-muted)" }}>
          Bookmarked roles feeding positive personalization signals into your recommendations.
        </p>
      </div>

      {err && <div className="alert alert-error">{err}</div>}

      {loading ? (
        <div className="card">Loading saved jobs...</div>
      ) : saved.length === 0 ? (
        <div className="card empty-state">
          No saved jobs yet. Explore <Link to="/search">Semantic Search</Link> or{" "}
          <Link to="/recommendations">Recommendations</Link> to save opportunities.
        </div>
      ) : (
        <div style={{ display: "flex", flexDirection: "column", gap: "12px" }}>
          {saved.map((item) => (
            <div key={item.id} className="card" style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: "16px", flexWrap: "wrap" }}>
              <div>
                <Link to={`/jobs/${item.job_id}`} style={{ fontWeight: 700, fontSize: "1.05rem", color: "var(--text)" }}>
                  {item.job?.title || "Job Listing"}
                </Link>
                <div style={{ fontSize: "0.9rem", color: "var(--text-muted)" }}>
                  {item.job?.company} • {item.job?.location} • Status:{" "}
                  <span className="badge badge-primary">{item.application_status}</span>
                </div>
                {item.notes && <div style={{ fontSize: "0.85rem", marginTop: "4px" }}>Notes: {item.notes}</div>}
              </div>

              <div style={{ display: "flex", gap: "8px" }}>
                <Link to={`/jobs/${item.job_id}`} className="btn btn-secondary btn-sm">Details</Link>
                <button className="btn btn-danger btn-sm" onClick={() => handleRemove(item.id)}>
                  <Trash2 size={14} /> Remove
                </button>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
