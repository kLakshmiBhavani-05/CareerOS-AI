import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Briefcase } from "lucide-react";
import { api } from "../services/api";
import { useAuth } from "../hooks/useAuth";

const STATUSES = ["saved", "applied", "interviewing", "offer", "rejected"];

export default function ApplicationsPage() {
  const { user } = useAuth();
  const [items, setItems] = useState([]);
  const [loading, setLoading] = useState(true);
  const [msg, setMsg] = useState("");
  const [err, setErr] = useState("");

  const loadItems = () => {
    setLoading(true);
    api
      .listSavedJobs()
      .then(setItems)
      .catch((e) => setErr(e.message))
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    if (user) loadItems();
    else setLoading(false);
  }, [user]);

  if (!user) {
    return (
      <div className="card empty-state">
        <h3>Sign in required</h3>
        <p>Sign in to track your job application pipeline.</p>
        <Link to="/auth" className="btn btn-primary">Sign In / Register</Link>
      </div>
    );
  }

  const updateStatus = async (savedId, newStatus, notes) => {
    setErr("");
    setMsg("");
    try {
      await api.updateSavedJobStatus(savedId, { application_status: newStatus, notes });
      setMsg(`Updated application status to '${newStatus}'.`);
      loadItems();
    } catch (e) {
      setErr(e.message);
    }
  };

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: "20px" }}>
      <div>
        <h1 style={{ margin: 0, display: "flex", alignItems: "center", gap: "8px" }}>
          <Briefcase size={22} color="var(--primary)" /> Application Tracking Pipeline
        </h1>
        <p style={{ margin: "4px 0 0", color: "var(--text-muted)" }}>
          Track progress from saved opportunities through applications, interviews, and offers.
        </p>
      </div>

      {err && <div className="alert alert-error">{err}</div>}
      {msg && <div className="alert alert-success">{msg}</div>}

      <div className="grid-4">
        {["saved", "applied", "interviewing", "offer"].map((st) => (
          <div key={st} className="card">
            <div style={{ fontSize: "0.82rem", color: "var(--text-muted)", textTransform: "capitalize" }}>{st}</div>
            <div style={{ fontSize: "1.5rem", fontWeight: 700 }}>
              {items.filter((i) => i.application_status === st).length}
            </div>
          </div>
        ))}
      </div>

      {loading ? (
        <div className="card">Loading pipeline...</div>
      ) : items.length === 0 ? (
        <div className="card empty-state">No tracked applications yet. Save a job first to begin tracking.</div>
      ) : (
        <div style={{ display: "flex", flexDirection: "column", gap: "12px" }}>
          {items.map((item) => (
            <div key={item.id} className="card" style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: "16px", flexWrap: "wrap" }}>
              <div>
                <Link to={`/jobs/${item.job_id}`} style={{ fontWeight: 700, color: "var(--text)" }}>
                  {item.job?.title || "Job"}
                </Link>
                <div style={{ fontSize: "0.88rem", color: "var(--text-muted)" }}>
                  {item.job?.company} • {item.job?.location}
                </div>
              </div>

              <div style={{ display: "flex", alignItems: "center", gap: "10px" }}>
                <select
                  className="select"
                  style={{ width: "160px" }}
                  value={item.application_status}
                  onChange={(e) => updateStatus(item.id, e.target.value, item.notes)}
                >
                  {STATUSES.map((s) => (
                    <option key={s} value={s}>{s}</option>
                  ))}
                </select>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
