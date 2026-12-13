const API_BASE = import.meta.env.VITE_API_BASE_URL || "/api/v1";

export function getToken() {
  return localStorage.getItem("careeros_token");
}

export function setToken(token) {
  if (token) {
    localStorage.setItem("careeros_token", token);
  } else {
    localStorage.removeItem("careeros_token");
  }
}

async function request(path, options = {}) {
  const token = getToken();
  const headers = { ...(options.headers || {}) };
  if (!(options.body instanceof FormData) && !headers["Content-Type"]) {
    headers["Content-Type"] = "application/json";
  }
  if (token) {
    headers["Authorization"] = `Bearer ${token}`;
  }

  const res = await fetch(`${API_BASE}${path}`, { ...options, headers });
  if (res.status === 204) {
    return null;
  }
  const text = await res.text();
  let data = null;
  try {
    data = text ? JSON.parse(text) : null;
  } catch {
    data = { detail: text };
  }
  if (!res.ok) {
    const msg = data?.detail
      ? typeof data.detail === "string"
        ? data.detail
        : JSON.stringify(data.detail)
      : `Request failed with status ${res.status}`;
    throw new Error(msg);
  }
  return data;
}

export const api = {
  health: () => request("/health"),
  register: (payload) => request("/auth/register", { method: "POST", body: JSON.stringify(payload) }),
  login: (payload) => request("/auth/login", { method: "POST", body: JSON.stringify(payload) }),
  me: () => request("/auth/me"),

  getProfile: () => request("/profiles/me"),
  updateProfile: (payload) => request("/profiles/me", { method: "PUT", body: JSON.stringify(payload) }),

  getPreferences: () => request("/preferences/me"),
  updatePreferences: (payload) => request("/preferences/me", { method: "PUT", body: JSON.stringify(payload) }),

  listJobs: (params = {}) => {
    const qs = new URLSearchParams(Object.entries(params).filter(([, v]) => v != null && v !== "")).toString();
    return request(`/jobs${qs ? `?${qs}` : ""}`);
  },
  getJob: (jobId) => request(`/jobs/${jobId}`),
  ingestSampleJobs: () => request("/jobs/ingest/sample", { method: "POST" }),
  ingestCsv: (file) => {
    const fd = new FormData();
    fd.append("file", file);
    return request("/jobs/ingest/csv", { method: "POST", body: fd });
  },

  searchJobs: (payload) => request("/search", { method: "POST", body: JSON.stringify(payload) }),
  getRecommendations: (topK = 10, queryContext = "") => {
    const qs = new URLSearchParams({ top_k: String(topK) });
    if (queryContext) qs.set("query_context", queryContext);
    return request(`/recommendations?${qs.toString()}`);
  },

  chatAgent: (payload) => request("/agent/chat", { method: "POST", body: JSON.stringify(payload) }),
  listConversations: () => request("/agent/conversations"),
  getConversation: (id) => request(`/agent/conversations/${id}`),
  getAgentLogs: () => request("/agent/logs"),

  listMemories: () => request("/memory"),
  upsertMemory: (payload) => request("/memory", { method: "POST", body: JSON.stringify(payload) }),
  deleteMemory: (id) => request(`/memory/${id}`, { method: "DELETE" }),

  listSavedJobs: () => request("/feedback/saved-jobs"),
  saveJob: (payload) => request("/feedback/saved-jobs", { method: "POST", body: JSON.stringify(payload) }),
  updateSavedJobStatus: (savedId, payload) =>
    request(`/feedback/saved-jobs/${savedId}`, { method: "PATCH", body: JSON.stringify(payload) }),
  deleteSavedJob: (savedId) => request(`/feedback/saved-jobs/${savedId}`, { method: "DELETE" }),
  submitFeedback: (payload) => request("/feedback", { method: "POST", body: JSON.stringify(payload) }),

  runEvaluation: (payload) => request("/evaluation/run", { method: "POST", body: JSON.stringify(payload) }),
  listEvaluationResults: () => request("/evaluation/results"),
  listEvaluationDatasets: () => request("/evaluation/datasets"),
};
