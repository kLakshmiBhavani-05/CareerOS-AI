import React from "react";
import { Link } from "react-router-dom";
import { Bookmark, ExternalLink, MapPin, ThumbsDown, ThumbsUp } from "lucide-react";

export default function JobCard({
  job,
  score,
  matchedSkills = [],
  missingSkills = [],
  explanation,
  onSave,
  onFeedback,
  actionDisabled = false,
}) {
  const jobId = job.job_id || job.id;
  const salaryText =
    job.salary_min && job.salary_max
      ? `${job.salary_currency || "USD"} ${job.salary_min.toLocaleString()} - ${job.salary_max.toLocaleString()}`
      : job.salary_min
      ? `${job.salary_currency || "USD"} ${job.salary_min.toLocaleString()}+`
      : "Salary not listed";

  return (
    <div className="card" style={{ display: "flex", flexDirection: "column", gap: "12px" }}>
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-start", gap: "12px" }}>
        <div>
          <div style={{ display: "flex", alignItems: "center", gap: "8px", flexWrap: "wrap" }}>
            <Link to={`/jobs/${jobId}`} style={{ fontSize: "1.1rem", fontWeight: 700, color: "var(--text)" }}>
              {job.title}
            </Link>
            {job.external_id && <span className="badge">{job.external_id}</span>}
            {job.is_synthetic && <span className="badge badge-warning">Synthetic Sample</span>}
          </div>
          <div style={{ color: "var(--text-muted)", fontSize: "0.92rem", marginTop: "3px" }}>
            <strong>{job.company}</strong> • <MapPin size={13} style={{ verticalAlign: "middle" }} /> {job.location} •{" "}
            <span className="badge badge-primary">{job.remote_type}</span>{" "}
            <span className="badge">{job.experience_level}</span>
          </div>
        </div>

        <div style={{ textAlign: "right", minWidth: "130px" }}>
          {typeof score === "number" && (
            <div style={{ fontWeight: 700, color: "var(--primary)", fontSize: "1.05rem" }}>
              {Math.round(score * 100)}% Alignment
            </div>
          )}
          <div style={{ fontSize: "0.84rem", color: "var(--text-muted)" }}>{salaryText}</div>
        </div>
      </div>

      <p style={{ margin: 0, fontSize: "0.92rem", color: "var(--text-muted)" }}>{job.description}</p>

      {explanation && (
        <div className="alert alert-info" style={{ margin: 0, padding: "10px 12px", fontSize: "0.86rem" }}>
          {explanation}
        </div>
      )}

      <div style={{ display: "flex", flexWrap: "wrap", gap: "6px" }}>
        {(matchedSkills.length > 0 ? matchedSkills : job.required_skills || job.skills || []).map((sk) => (
          <span key={`m-${sk}`} className={`badge ${matchedSkills.length > 0 ? "badge-success" : ""}`}>
            {matchedSkills.length > 0 ? `✓ ${sk}` : sk}
          </span>
        ))}
        {missingSkills.map((sk) => (
          <span key={`gap-${sk}`} className="badge badge-danger">
            Gap: {sk}
          </span>
        ))}
      </div>

      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: "8px", paddingTop: "6px", borderTop: "1px solid var(--border)" }}>
        <div style={{ display: "flex", gap: "8px", flexWrap: "wrap" }}>
          <Link to={`/jobs/${jobId}`} className="btn btn-secondary btn-sm">
            View Details <ExternalLink size={14} />
          </Link>
          {onSave && (
            <button className="btn btn-primary btn-sm" onClick={() => onSave(jobId)} disabled={actionDisabled}>
              <Bookmark size={14} /> Save Job
            </button>
          )}
        </div>

        {onFeedback && (
          <div style={{ display: "flex", gap: "6px" }}>
            <button
              className="btn btn-secondary btn-sm"
              onClick={() => onFeedback(jobId, "positive")}
              disabled={actionDisabled}
              title="Relevant match"
            >
              <ThumbsUp size={14} /> Relevant
            </button>
            <button
              className="btn btn-danger btn-sm"
              onClick={() => onFeedback(jobId, "dismissed")}
              disabled={actionDisabled}
              title="Dismiss recommendation"
            >
              <ThumbsDown size={14} /> Dismiss
            </button>
          </div>
        )}
      </div>
    </div>
  );
}
