import React, { useEffect, useState } from "react";
import { Search, Upload } from "lucide-react";
import { api } from "../services/api";
import { useAuth } from "../hooks/useAuth";
import JobCard from "../components/JobCard";

export default function SearchPage() {
  const { user } = useAuth();
  const [query, setQuery] = useState("Python FastAPI AI engineer RAG");
  const [mode, setMode] = useState("hybrid");
  const [experienceLevel, setExperienceLevel] = useState("");
  const [remoteType, setRemoteType] = useState("");
  const [location, setLocation] = useState("");
  const [minSalary, setMinSalary] = useState("");
  const [results, setResults] = useState([]);
  const [loading, setLoading] = useState(false);
  const [notice, setNotice] = useState("");
  const [err, setErr] = useState("");

  const runSearch = async (e) => {
    if (e) e.preventDefault();
    setLoading(true);
    setErr("");
    try {
      const data = await api.searchJobs({
        query: query || "software engineer",
        mode,
        experience_level: experienceLevel || null,
        remote_type: remoteType || null,
        location: location || null,
        min_salary: minSalary ? Number(minSalary) : null,
        top_k: 15,
      });
      setResults(data.results || []);
    } catch (error) {
      setErr(error.message);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    runSearch();
  }, []);

  const handleSave = async (jobId) => {
    if (!user) {
      setErr("Please sign in to save jobs.");
      return;
    }
    try {
      await api.saveJob({ job_id: jobId, application_status: "saved" });
      setNotice("Job saved to your tracker!");
    } catch (error) {
      setErr(error.message);
    }
  };

  const handleCsvUpload = async (e) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setErr("");
    setNotice("");
    try {
      const summary = await api.ingestCsv(file);
      setNotice(
        `CSV Ingested: ${summary.created} created, ${summary.updated} updated, ${summary.duplicates_skipped} duplicates skipped.`
      );
      runSearch();
    } catch (error) {
      setErr(error.message);
    }
  };

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: "20px" }}>
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: "12px" }}>
        <div>
          <h1 style={{ margin: 0 }}>Semantic & Hybrid Job Search</h1>
          <p style={{ margin: "4px 0 0", color: "var(--text-muted)" }}>
            Combines Sentence-Transformer embeddings with TF-IDF keyword retrieval and structured filters.
          </p>
        </div>
        {user && (
          <label className="btn btn-secondary btn-sm" style={{ cursor: "pointer" }}>
            <Upload size={15} /> Import CSV Jobs
            <input type="file" accept=".csv" style={{ display: "none" }} onChange={handleCsvUpload} />
          </label>
        )}
      </div>

      {err && <div className="alert alert-error">{err}</div>}
      {notice && <div className="alert alert-success">{notice}</div>}

      <form onSubmit={runSearch} className="card" style={{ display: "flex", flexDirection: "column", gap: "14px" }}>
        <div style={{ display: "flex", gap: "10px", flexWrap: "wrap" }}>
          <input
            className="input"
            style={{ flex: 1, minWidth: "240px" }}
            placeholder="Natural language search (e.g., ML intern building recommendation ranking)..."
            value={query}
            onChange={(e) => setQuery(e.target.value)}
          />
          <select className="select" style={{ width: "160px" }} value={mode} onChange={(e) => setMode(e.target.value)}>
            <option value="hybrid">Hybrid Mode</option>
            <option value="semantic">Semantic Only</option>
            <option value="keyword">Keyword Only</option>
          </select>
          <button className="btn btn-primary" type="submit" disabled={loading}>
            <Search size={16} /> {loading ? "Searching..." : "Search"}
          </button>
        </div>

        <div className="grid-4">
          <select className="select" value={experienceLevel} onChange={(e) => setExperienceLevel(e.target.value)}>
            <option value="">All Experience Levels</option>
            <option value="internship">Internship</option>
            <option value="entry_level">Entry Level</option>
            <option value="mid_level">Mid Level</option>
            <option value="senior">Senior</option>
          </select>
          <select className="select" value={remoteType} onChange={(e) => setRemoteType(e.target.value)}>
            <option value="">Any Work Mode</option>
            <option value="remote">Remote</option>
            <option value="hybrid">Hybrid</option>
            <option value="onsite">Onsite</option>
          </select>
          <input
            className="input"
            placeholder="Location filter (e.g. San Francisco)"
            value={location}
            onChange={(e) => setLocation(e.target.value)}
          />
          <input
            className="input"
            type="number"
            placeholder="Min salary (e.g. 90000)"
            value={minSalary}
            onChange={(e) => setMinSalary(e.target.value)}
          />
        </div>
      </form>

      {loading ? (
        <div className="card">Searching vector & keyword indexes...</div>
      ) : results.length === 0 ? (
        <div className="card empty-state">No jobs matched your query and filters. Try broadening your criteria.</div>
      ) : (
        <div style={{ display: "flex", flexDirection: "column", gap: "14px" }}>
          {results.map((hit) => (
            <JobCard
              key={hit.job.id}
              job={hit.job}
              score={hit.combined_score}
              explanation={`Retrieval Breakdown — Semantic: ${(hit.semantic_score * 100).toFixed(1)}% | Keyword: ${(hit.keyword_score * 100).toFixed(1)}% | Combined: ${(hit.combined_score * 100).toFixed(1)}%`}
              onSave={handleSave}
            />
          ))}
        </div>
      )}
    </div>
  );
}
