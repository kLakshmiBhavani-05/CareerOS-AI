import React, { useEffect, useState } from "react";
import { Activity, Play } from "lucide-react";
import { api } from "../services/api";
import { useAuth } from "../hooks/useAuth";

export default function EvaluationPage() {
  const { user } = useAuth();
  const [results, setResults] = useState([]);
  const [health, setHealth] = useState(null);
  const [logs, setLogs] = useState([]);
  const [runName, setRunName] = useState("dashboard-eval-run");
  const [kValue, setKValue] = useState(5);
  const [running, setRunning] = useState(false);
  const [err, setErr] = useState("");
  const [msg, setMsg] = useState("");

  const loadDashboard = async () => {
    try {
      const [h, r] = await Promise.all([api.health(), api.listEvaluationResults()]);
      setHealth(h);
      setResults(r || []);
      if (user) {
        const l = await api.getAgentLogs();
        setLogs(l || []);
      }
    } catch (e) {
      setErr(e.message);
    }
  };

  useEffect(() => {
    loadDashboard();
  }, [user]);

  const triggerRun = async (e) => {
    e.preventDefault();
    if (!user) {
      setErr("Sign in to execute a new evaluation benchmark run.");
      return;
    }
    setRunning(true);
    setErr("");
    setMsg("");
    try {
      const res = await api.runEvaluation({
        run_name: runName,
        prompt_version: "v1",
        k_value: Number(kValue),
        use_agent_eval: true,
      });
      setMsg(`Completed evaluation run '${res.run_name}' (NDCG@${res.k_value}: ${(res.ndcg_at_k * 100).toFixed(1)}%).`);
      await loadDashboard();
    } catch (e) {
      setErr(e.message);
    } finally {
      setRunning(false);
    }
  };

  const latest = results[0];

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: "20px" }}>
      <div>
        <h1 style={{ margin: 0, display: "flex", alignItems: "center", gap: "8px" }}>
          <Activity size={22} color="var(--primary)" /> LLM Evaluation & System Monitoring
        </h1>
        <p style={{ margin: "4px 0 0", color: "var(--text-muted)" }}>
          Repeatable retrieval benchmarks (Precision@K, Recall@K, MAP, NDCG@K), structured JSON validity,
          tool execution reliability, and groundedness verification.
        </p>
      </div>

      {err && <div className="alert alert-error">{err}</div>}
      {msg && <div className="alert alert-success">{msg}</div>}

      {health && (
        <div className="grid-4">
          <div className="card">
            <div className="field-label">API Health</div>
            <strong style={{ color: "var(--success)" }}>{health.status.toUpperCase()}</strong>
          </div>
          <div className="card">
            <div className="field-label">Embedding Model</div>
            <strong style={{ fontSize: "0.86rem" }}>{health.embedding_model}</strong>
          </div>
          <div className="card">
            <div className="field-label">LLM Provider</div>
            <strong>{health.llm_provider}</strong>
          </div>
          <div className="card">
            <div className="field-label">Active Jobs Indexed</div>
            <strong>{health.active_jobs}</strong>
          </div>
        </div>
      )}

      <form onSubmit={triggerRun} className="card" style={{ display: "flex", gap: "12px", alignItems: "flex-end", flexWrap: "wrap" }}>
        <div style={{ flex: 1, minWidth: "200px" }}>
          <label className="field-label">Evaluation Run Name</label>
          <input className="input" value={runName} onChange={(e) => setRunName(e.target.value)} />
        </div>
        <div style={{ width: "120px" }}>
          <label className="field-label">Top-K</label>
          <input className="input" type="number" min={1} max={15} value={kValue} onChange={(e) => setKValue(e.target.value)} />
        </div>
        <button className="btn btn-primary" type="submit" disabled={running}>
          <Play size={16} /> {running ? "Running Suite..." : "Run Evaluation Suite"}
        </button>
      </form>

      {latest && (
        <div className="card">
          <h3 className="card-title">Latest Benchmark: {latest.run_name} (K={latest.k_value})</h3>
          <div className="grid-4" style={{ marginTop: "12px" }}>
            {[
              ["Precision@K", latest.precision_at_k],
              ["Recall@K", latest.recall_at_k],
              ["MAP", latest.mean_average_precision],
              ["NDCG@K", latest.ndcg_at_k],
              ["Structured JSON Valid", latest.structured_validity_rate],
              ["Tool Success Rate", latest.tool_execution_success_rate],
              ["Groundedness Rate", latest.groundedness_rate],
            ].map(([label, val]) => (
              <div key={label} style={{ padding: "10px", background: "var(--surface-muted)", borderRadius: "8px" }}>
                <div style={{ fontSize: "0.8rem", color: "var(--text-muted)" }}>{label}</div>
                <div style={{ fontSize: "1.2rem", fontWeight: 700, margin: "4px 0" }}>
                  {(Number(val) * 100).toFixed(1)}%
                </div>
                <div className="progress-track">
                  <div className="progress-fill" style={{ width: `${Math.min(100, Number(val) * 100)}%` }} />
                </div>
              </div>
            ))}
            <div style={{ padding: "10px", background: "var(--surface-muted)", borderRadius: "8px" }}>
              <div style={{ fontSize: "0.8rem", color: "var(--text-muted)" }}>Avg Latency</div>
              <div style={{ fontSize: "1.2rem", fontWeight: 700, margin: "4px 0" }}>
                {latest.avg_latency_ms.toFixed(1)} ms
              </div>
            </div>
          </div>
        </div>
      )}

      {results.length > 0 && (
        <div className="card" style={{ overflowX: "auto" }}>
          <h3 className="card-title">Evaluation Run History</h3>
          <table style={{ width: "100%", borderCollapse: "collapse", fontSize: "0.88rem" }}>
            <thead>
              <tr style={{ textAlign: "left", borderBottom: "1px solid var(--border)" }}>
                <th style={{ padding: "8px" }}>Run</th>
                <th style={{ padding: "8px" }}>Model</th>
                <th style={{ padding: "8px" }}>P@K</th>
                <th style={{ padding: "8px" }}>R@K</th>
                <th style={{ padding: "8px" }}>MAP</th>
                <th style={{ padding: "8px" }}>NDCG@K</th>
                <th style={{ padding: "8px" }}>Grounded</th>
                <th style={{ padding: "8px" }}>Latency</th>
              </tr>
            </thead>
            <tbody>
              {results.map((r) => (
                <tr key={r.id} style={{ borderBottom: "1px solid var(--border)" }}>
                  <td style={{ padding: "8px", fontWeight: 600 }}>{r.run_name}</td>
                  <td style={{ padding: "8px" }}>{r.model_name}</td>
                  <td style={{ padding: "8px" }}>{(r.precision_at_k * 100).toFixed(1)}%</td>
                  <td style={{ padding: "8px" }}>{(r.recall_at_k * 100).toFixed(1)}%</td>
                  <td style={{ padding: "8px" }}>{(r.mean_average_precision * 100).toFixed(1)}%</td>
                  <td style={{ padding: "8px" }}>{(r.ndcg_at_k * 100).toFixed(1)}%</td>
                  <td style={{ padding: "8px" }}>{(r.groundedness_rate * 100).toFixed(1)}%</td>
                  <td style={{ padding: "8px" }}>{r.avg_latency_ms.toFixed(1)} ms</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {logs.length > 0 && (
        <div className="card">
          <h3 className="card-title">Recent Agent Execution Logs</h3>
          <div style={{ display: "flex", flexDirection: "column", gap: "8px" }}>
            {logs.slice(0, 6).map((l) => (
              <div key={l.id} style={{ padding: "8px 12px", background: "var(--surface-muted)", borderRadius: "8px", fontSize: "0.85rem" }}>
                <strong>{l.intent}</strong> — "{l.user_query}" ({l.latency_ms}ms) •{" "}
                <span className={`badge ${l.tool_success ? "badge-success" : "badge-danger"}`}>
                  {l.tool_success ? "Tools OK" : "Tool Error"}
                </span>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
