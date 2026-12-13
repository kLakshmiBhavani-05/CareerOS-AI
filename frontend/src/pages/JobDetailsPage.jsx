import React, { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { ArrowLeft, Bookmark, ExternalLink, MapPin } from "lucide-react";
import { api } from "../services/api";
import { useAuth } from "../hooks/useAuth";

export default function JobDetailsPage() {
  const { jobId } = useParams();
  const { user } = useAuth();
  const [job, setJob] = useState(null);
  const [loading, setLoading] = useState(true);
  const [msg, setMsg] = useState("");
  const [err, setErr] = useState("");

  useEffect(() => {
    api
      .getJob(jobId)
      .then(setJob)
      .catch((e) => setErr(e.message))
      .finally(() => setLoading(false));
  }, [jobId]);

  const handleSave = async () => {
    if (!user) {
      setErr("Sign in to save jobs.");
      return;
    }
    try {
      await api.saveJob({ job_id: jobId, application_status: "saved" });
      setMsg("Saved to your job list.");
    } catch (e) {
      setErr(e.message);
    }
  };

  if (loading) return <div className="card">Loading job details...</div>;
  if (err && !job) return <div className="alert alert-error">{err}</div>;
  if (!job) return <div className="card empty-state">Job not found.</div>;

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: "18px" }}>
      <Link to="/search" className="btn btn-secondary btn-sm" style={{ alignSelf: "flex-start" }}>
        <ArrowLeft size={15} /> Back to Search
      </Link>

      {err && <div className="alert alert-error">{err}</div>}
      {msg && <div className="alert alert-success">{msg}</div>}

      <div className="card" style={{ display: "flex", flexDirection: "column", gap: "14px" }}>
        <div style={{ display: "flex", justifyContent: "space-between", flexWrap: "wrap", gap: "12px" }}>
          <div>
            <div style={{ display: "flex", gap: "8px", alignItems: "center", flexWrap: "wrap" }}>
              <h1 style={{ margin: 0 }}>{job.title}</h1>
              {job.external_id && <span className="badge">{job.external_id}</span>}
              {job.is_synthetic && <span className="badge badge-warning">Synthetic Sample</span>}
            </div>
            <div style={{ color: "var(--text-muted)", marginTop: "6px" }}>
              <strong>{job.company}</strong> • <MapPin size={14} style={{ verticalAlign: "middle" }} /> {job.location} •{" "}
              {job.remote_type} • {job.experience_level}
            </div>
          </div>

          <div style={{ display: "flex", gap: "8px", alignItems: "flex-start" }}>
            <button className="btn btn-primary btn-sm" onClick={handleSave}>
              <Bookmark size={15} /> Save Job
            </button>
            {job.application_url && (
              <a href={job.application_url} target="_blank" rel="noreferrer" className="btn btn-secondary btn-sm">
                Source Link <ExternalLink size={14} />
              </a>
            )}
          </div>
        </div>

        <div className="grid-3">
          <div className="card" style={{ background: "var(--surface-muted)", boxShadow: "none" }}>
            <div className="field-label">Compensation</div>
            <strong>
              {job.salary_min || job.salary_max
                ? `${job.salary_currency} ${(job.salary_min || 0).toLocaleString()} - ${(job.salary_max || 0).toLocaleString()}`
                : "Not specified"}
            </strong>
          </div>
          <div className="card" style={{ background: "var(--surface-muted)", boxShadow: "none" }}>
            <div className="field-label">Min Experience</div>
            <strong>{job.min_years_experience} year(s)</strong>
          </div>
          <div className="card" style={{ background: "var(--surface-muted)", boxShadow: "none" }}>
            <div className="field-label">Data Source</div>
            <strong>{job.source}</strong>
          </div>
        </div>

        <div>
          <h3>Role Description</h3>
          <p style={{ margin: 0, color: "var(--text-muted)" }}>{job.description}</p>
        </div>

        {job.requirements && (
          <div>
            <h3>Requirements</h3>
            <p style={{ margin: 0, color: "var(--text-muted)" }}>{job.requirements}</p>
          </div>
        )}

        <div>
          <h3>Extracted Technical Skills</h3>
          <div style={{ display: "flex", gap: "8px", flexWrap: "wrap" }}>
            {(job.skills || []).map((sk) => (
              <span key={sk} className="badge badge-primary">{sk}</span>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}
