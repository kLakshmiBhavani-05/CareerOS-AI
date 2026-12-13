import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Bot, Brain, Send, Trash2, Wrench } from "lucide-react";
import { api } from "../services/api";
import { useAuth } from "../hooks/useAuth";

export default function AssistantPage() {
  const { user } = useAuth();
  const [conversationId, setConversationId] = useState(null);
  const [messages, setMessages] = useState([]);
  const [memories, setMemories] = useState([]);
  const [lastMeta, setLastMeta] = useState(null);
  const [input, setInput] = useState("");
  const [sending, setSending] = useState(false);
  const [err, setErr] = useState("");

  const loadMemories = () => {
    api.listMemories().then(setMemories).catch(() => {});
  };

  useEffect(() => {
    if (user) {
      loadMemories();
    }
  }, [user]);

  if (!user) {
    return (
      <div className="card empty-state">
        <h3>Sign in required</h3>
        <p>Please sign in to chat with the LangGraph AI Career Assistant and persist memory.</p>
        <Link to="/auth" className="btn btn-primary">Sign In / Register</Link>
      </div>
    );
  }

  const sendPrompt = async (promptText) => {
    const text = (promptText ?? input).trim();
    if (!text) return;
    setErr("");
    setSending(true);
    setMessages((prev) => [...prev, { role: "user", content: text }]);
    if (!promptText) setInput("");

    try {
      const res = await api.chatAgent({ message: text, conversation_id: conversationId, top_k: 5 });
      setConversationId(res.conversation_id);
      setLastMeta(res);
      setMessages((prev) => [
        ...prev,
        {
          role: "assistant",
          content: res.reply,
          structured: res.structured_output,
          tools: res.tools_invoked,
        },
      ]);
      loadMemories();
    } catch (e) {
      setErr(e.message);
    } finally {
      setSending(false);
    }
  };

  const handleDeleteMemory = async (id) => {
    try {
      await api.deleteMemory(id);
      loadMemories();
    } catch (e) {
      setErr(e.message);
    }
  };

  return (
    <div className="grid-2" style={{ gridTemplateColumns: "2fr 1fr", alignItems: "start" }}>
      <div className="card" style={{ display: "flex", flexDirection: "column", gap: "14px" }}>
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
          <div>
            <h2 style={{ margin: 0, display: "flex", alignItems: "center", gap: "8px" }}>
              <Bot size={20} color="var(--primary)" /> AI Career Assistant
            </h2>
            <div style={{ fontSize: "0.84rem", color: "var(--text-muted)" }}>
              LangGraph agent with persistent memory, tool calling, and grounded RAG citations
            </div>
          </div>
          {conversationId && (
            <button
              className="btn btn-secondary btn-sm"
              onClick={() => {
                setConversationId(null);
                setMessages([]);
                setLastMeta(null);
              }}
            >
              New Session
            </button>
          )}
        </div>

        <div style={{ display: "flex", gap: "8px", flexWrap: "wrap" }}>
          {[
            "I know Python, FastAPI, and pgvector. Find AI internships in San Francisco.",
            "Recommend jobs matching my profile",
            "What do you remember about my preferences?",
          ].map((q) => (
            <button key={q} className="btn btn-secondary btn-sm" onClick={() => sendPrompt(q)} disabled={sending}>
              {q}
            </button>
          ))}
        </div>

        {err && <div className="alert alert-error">{err}</div>}

        <div className="chat-window">
          {messages.length === 0 ? (
            <div className="empty-state">
              Ask about internships, new-grad roles, skill gaps, or tell me your target salary and locations.
            </div>
          ) : (
            messages.map((m, idx) => (
              <div key={idx} className={`chat-bubble ${m.role}`}>
                <div>{m.content}</div>
                {m.structured?.citations?.length > 0 && (
                  <div style={{ marginTop: "10px", paddingTop: "8px", borderTop: "1px solid var(--border)", fontSize: "0.82rem" }}>
                    <strong>Grounded Sources:</strong>
                    <div style={{ display: "flex", flexWrap: "wrap", gap: "6px", marginTop: "6px" }}>
                      {m.structured.citations.map((c) => (
                        <Link key={c.job_id} to={`/jobs/${c.job_id}`} className="badge badge-primary">
                          [{c.external_id || c.job_id.slice(0, 6)}] {c.title}
                        </Link>
                      ))}
                    </div>
                  </div>
                )}
              </div>
            ))
          )}
        </div>

        <form
          onSubmit={(e) => {
            e.preventDefault();
            sendPrompt();
          }}
          style={{ display: "flex", gap: "10px" }}
        >
          <input
            className="input"
            placeholder="Ask the career agent (e.g., Find remote Python ML roles paying $110k+)..."
            value={input}
            onChange={(e) => setInput(e.target.value)}
            disabled={sending}
          />
          <button className="btn btn-primary" type="submit" disabled={sending || !input.trim()}>
            <Send size={16} /> {sending ? "Thinking..." : "Send"}
          </button>
        </form>
      </div>

      <div style={{ display: "flex", flexDirection: "column", gap: "16px" }}>
        <div className="card">
          <h3 className="card-title" style={{ display: "flex", alignItems: "center", gap: "8px" }}>
            <Brain size={17} color="var(--primary)" /> Persistent Memory ({memories.length})
          </h3>
          {memories.length === 0 ? (
            <p style={{ margin: 0, fontSize: "0.86rem", color: "var(--text-muted)" }}>
              No structured memories stored yet. Mention your skills, roles, or locations in chat.
            </p>
          ) : (
            <div style={{ display: "flex", flexDirection: "column", gap: "8px" }}>
              {memories.map((m) => (
                <div
                  key={m.id}
                  style={{
                    display: "flex",
                    justifyContent: "space-between",
                    alignItems: "center",
                    padding: "8px 10px",
                    borderRadius: "8px",
                    background: "var(--surface-muted)",
                    fontSize: "0.84rem",
                  }}
                >
                  <div>
                    <span className="badge badge-primary" style={{ marginRight: "6px" }}>
                      {m.memory_type}
                    </span>
                    <strong>{m.memory_value}</strong>
                  </div>
                  <button
                    className="btn btn-danger btn-sm"
                    style={{ padding: "4px 7px" }}
                    onClick={() => handleDeleteMemory(m.id)}
                    title="Delete memory"
                  >
                    <Trash2 size={13} />
                  </button>
                </div>
              ))}
            </div>
          )}
        </div>

        {lastMeta && (
          <div className="card">
            <h3 className="card-title" style={{ display: "flex", alignItems: "center", gap: "8px" }}>
              <Wrench size={17} color="var(--primary)" /> Last Execution Trace
            </h3>
            <div style={{ fontSize: "0.83rem", color: "var(--text-muted)", marginBottom: "8px" }}>
              Intent: <strong>{lastMeta.structured_output.intent}</strong> • Provider:{" "}
              <strong>{lastMeta.provider}</strong> • Latency: <strong>{lastMeta.latency_ms}ms</strong>
            </div>
            <div style={{ display: "flex", flexDirection: "column", gap: "6px" }}>
              {lastMeta.tools_invoked.map((t, idx) => (
                <div key={idx} style={{ fontSize: "0.82rem", padding: "6px 8px", background: "var(--surface-muted)", borderRadius: "6px" }}>
                  <span className={`badge ${t.success ? "badge-success" : "badge-danger"}`} style={{ marginRight: "6px" }}>
                    {t.tool_name}
                  </span>
                  {t.result_summary}
                </div>
              ))}
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
