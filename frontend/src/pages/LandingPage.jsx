import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Activity, Bot, Database, Search, ShieldCheck, Sparkles } from "lucide-react";
import { api } from "../services/api";
import { useAuth } from "../hooks/useAuth";

export default function LandingPage() {
  const { user } = useAuth();
  const [health, setHealth] = useState(null);

  useEffect(() => {
    api.health().then(setHealth).catch(() => setHealth(null));
  }, []);

  return (
    <div>
      <section className="hero">
        <div className="badge badge-primary" style={{ marginBottom: "14px", background: "rgba(99,102,241,0.22)", color: "#e0e7ff" }}>
          LangGraph + pgvector + Grounded RAG + LLM Evaluation
        </div>
        <h1 style={{ margin: "0 0 12px", fontSize: "2.1rem", lineHeight: 1.2 }}>
          CareerOS AI — Autonomous Career Intelligence Platform
        </h1>
        <p style={{ margin: "0 0 24px", maxWidth: "740px", color: "#cbd5e1", fontSize: "1.03rem" }}>
          Discover early-career roles and internships through natural-language AI conversations,
          persistent candidate memory, hybrid semantic + TF-IDF retrieval, explainable ranking, and
          repeatable evaluation metrics.
        </p>
        <div style={{ display: "flex", gap: "12px", flexWrap: "wrap" }}>
          <Link to={user ? "/assistant" : "/auth"} className="btn btn-primary">
            <Bot size={17} /> {user ? "Open AI Career Assistant" : "Get Started / Sign In"}
          </Link>
          <Link to="/search" className="btn btn-secondary">
            <Search size={17} /> Explore Semantic Job Search
          </Link>
          <Link to="/evaluation" className="btn btn-secondary">
            <Activity size={17} /> View Eval Dashboard
          </Link>
        </div>
      </section>

      {health && (
        <div className="grid-4" style={{ marginBottom: "24px" }}>
          <div className="card">
            <div style={{ fontSize: "0.8rem", color: "var(--text-muted)" }}>System Status</div>
            <div style={{ fontSize: "1.3rem", fontWeight: 700, color: "var(--success)" }}>
              {health.status.toUpperCase()}
            </div>
          </div>
          <div className="card">
            <div style={{ fontSize: "0.8rem", color: "var(--text-muted)" }}>Active Job Records</div>
            <div style={{ fontSize: "1.3rem", fontWeight: 700 }}>{health.active_jobs}</div>
          </div>
          <div className="card">
            <div style={{ fontSize: "0.8rem", color: "var(--text-muted)" }}>LLM Provider Mode</div>
            <div style={{ fontSize: "1.05rem", fontWeight: 700 }}>{health.llm_provider}</div>
          </div>
          <div className="card">
            <div style={{ fontSize: "0.8rem", color: "var(--text-muted)" }}>Database Dialect</div>
            <div style={{ fontSize: "1.05rem", fontWeight: 700 }}>{health.database_dialect}</div>
          </div>
        </div>
      )}

      <div className="grid-3">
        <div className="card">
          <Bot size={22} color="var(--primary)" />
          <h3 className="card-title" style={{ marginTop: "10px" }}>LangGraph Tool-Calling Agent</h3>
          <p style={{ margin: 0, color: "var(--text-muted)", fontSize: "0.92rem" }}>
            Extracts career preferences, updates persistent PostgreSQL memory, runs real search & recommendation
            tools, and enforces structured JSON citations.
          </p>
        </div>
        <div className="card">
          <Sparkles size={22} color="var(--primary)" />
          <h3 className="card-title" style={{ marginTop: "10px" }}>Explainable Hybrid Ranking</h3>
          <p style={{ margin: 0, color: "var(--text-muted)", fontSize: "0.92rem" }}>
            Combines Sentence-Transformer embeddings, TF-IDF keyword scoring, skill gap analysis, and damped
            user-feedback personalization without protected demographic features.
          </p>
        </div>
        <div className="card">
          <ShieldCheck size={22} color="var(--primary)" />
          <h3 className="card-title" style={{ marginTop: "10px" }}>Grounded RAG & Evaluation</h3>
          <p style={{ margin: 0, color: "var(--text-muted)", fontSize: "0.92rem" }}>
            Refuses fabricated listings when context is insufficient and benchmarks Precision@K, Recall@K, MAP,
            NDCG@K, tool success, and groundedness.
          </p>
        </div>
      </div>

      <div className="alert alert-info" style={{ marginTop: "24px", display: "flex", alignItems: "center", gap: "10px" }}>
        <Database size={18} />
        <span>
          <strong>Dataset Notice:</strong> Pre-loaded jobs are clearly labelled synthetic sample records designed
          for realistic development, semantic search verification, and reproducible evaluation.
        </span>
      </div>
    </div>
  );
}
