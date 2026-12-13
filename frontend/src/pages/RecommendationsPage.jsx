import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { RefreshCw, Sparkles } from "lucide-react";
import { api } from "../services/api";
import { useAuth } from "../hooks/useAuth";
import JobCard from "../components/JobCard";

export default function RecommendationsPage() {
  const { user } = useAuth();
  const [recs, setRecs] = useState([]);
  const [weights, setWeights] = useState(null);
  const [queryContext, setQueryContext] = useState("");
  const [loading, setLoading] = useState(true);
  const [notice, setNotice] = useState("");
  const [err, setErr] = useState("");

  const loadRecommendations = async (ctx = "") => {
    setLoading(true);
    setErr("");
    try {
      const data = await api.getRecommendations(10, ctx);
      setRecs(data.recommendations || []);
      setWeights(data.scoring_weights || null);
    } catch (error) {
      setErr(error.message);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    if (user) {
      loadRecommendations();
    } else {
      setLoading(false);
    }
  }, [user]);

  if (!user) {
    return (
      <div className="card empty-state">
        <h3>Sign in required</h3>
        <p>Please sign in to view personalized, explainable job recommendations.</p>
        <Link to="/auth" className="btn btn-primary">Sign In / Register</Link>
      </div>
    );
  }

  const handleSave = async (jobId) => {
    try {
      await api.saveJob({ job_id: jobId, application_status: "saved" });
      setNotice("Saved job and recorded positive personalization signal.");
    } catch (e) {
      setErr(e.message);
    }
  };

  const handleFeedback = async (jobId, feedbackType) => {
    try {
      await api.submitFeedback({ job_id: jobId, feedback_type: feedbackType });
      setNotice(`Recorded '${feedbackType}' feedback. Refreshing rankings...`);
      await loadRecommendations(queryContext);
    } catch (e) {
      setErr(e.message);
    }
  };

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: "20px" }}>
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: "12px" }}>
        <div>
          <h1 style={{ margin: 0, display: "flex", alignItems: "center", gap: "8px" }}>
            <Sparkles size={22} color="var(--primary)" /> Personalized Recommendations
          </h1>
          <p style={{ margin: "4px 0 0", color: "var(--text-muted)" }}>
            Explainable preference & skill alignment ranking (never a probability of getting hired).
          </p>
        </div>
        <button className="btn btn-secondary btn-sm" onClick={() => loadRecommendations(queryContext)} disabled={loading}>
          <RefreshCw size={15} /> Refresh Rankings
        </button>
      </div>

      <form
        onSubmit={(e) => {
          e.preventDefault();
          loadRecommendations(queryContext);
        }}
        className="card"
        style={{ display: "flex", gap: "10px" }}
      >
        <input
          className="input"
          placeholder="Optional focus (e.g., RAG evaluation, remote backend startups)..."
          value={queryContext}
          onChange={(e) => setQueryContext(e.target.value)}
        />
        <button className="btn btn-primary" type="submit" disabled={loading}>Apply Context</button>
      </form>

      {weights && (
        <div className="card" style={{ padding: "14px 18px" }}>
          <div style={{ fontSize: "0.84rem", fontWeight: 600, marginBottom: "6px" }}>Scoring Weights Transparency</div>
          <div style={{ display: "flex", gap: "8px", flexWrap: "wrap" }}>
            {Object.entries(weights)
              .filter(([k]) => k !== "note")
              .map(([k, v]) => (
                <span key={k} className="badge">
                  {k.replace("_", " ")}: {Math.round(Number(v) * 100)}%
                </span>
              ))}
          </div>
        </div>
      )}

      {err && <div className="alert alert-error">{err}</div>}
      {notice && <div className="alert alert-success">{notice}</div>}

      {loading ? (
        <div className="card">Computing personalized alignment rankings...</div>
      ) : recs.length === 0 ? (
        <div className="card empty-state">No active recommendations available.</div>
      ) : (
        <div style={{ display: "flex", flexDirection: "column", gap: "16px" }}>
          {recs.map((rec) => (
            <div key={rec.job_id} style={{ display: "flex", flexDirection: "column", gap: "8px" }}>
              <JobCard
                job={rec}
                score={rec.recommendation_score}
                matchedSkills={rec.matched_skills}
                missingSkills={rec.missing_skills}
                explanation={rec.explanation}
                onSave={handleSave}
                onFeedback={handleFeedback}
              />
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
