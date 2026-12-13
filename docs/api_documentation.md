# CareerOS AI — REST API Documentation

Base URL: `/api/v1` (interactive OpenAPI docs available at `/docs` and `/redoc`).

## Health
- `GET /health` and `GET /api/v1/health` — Returns service status, database connectivity, active job count, active LLM provider, and embedding model.

## Authentication (`/api/v1/auth`)
- `POST /auth/register` — Register a new candidate account (`email`, `full_name`, `password`). Initializes profile and preference records.
- `POST /auth/login` — Authenticate and receive a JWT `access_token`.
- `GET /auth/me` — Retrieve authenticated user metadata (requires Bearer token).

## Candidate Profile & Preferences
- `GET /profiles/me` — Get candidate profile and normalized technical skills.
- `PUT /profiles/me` — Update headline, education, experience, resume summary, links, and technical skills.
- `GET /preferences/me` — Get preferred roles, locations, remote preference, experience level, min salary, and career goals.
- `PUT /preferences/me` — Update career preferences.

## Jobs & Ingestion (`/api/v1/jobs`)
- `GET /jobs` — List active jobs with optional filters (`experience_level`, `remote_type`, `location`, `limit`, `offset`).
- `GET /jobs/{job_id}` — Fetch full job record and extracted skills.
- `POST /jobs` — Create or incrementally update a job and regenerate its embedding (auth required).
- `POST /jobs/ingest/csv` — Upload a `.csv` file for validated, deduplicated batch ingestion (auth required).
- `POST /jobs/ingest/sample` — Idempotently ingest `data/sample_jobs.csv` (auth required).

## Search & Recommendations
- `POST /search` — Hybrid, semantic-only, or keyword-only job retrieval with filters (`location`, `role`, `remote_type`, `experience_level`, `min_salary`, `top_k`).
- `POST /search/semantic` — Vector-only semantic similarity search.
- `GET /recommendations` — Generate explainable personalized recommendations with `matched_skills`, `missing_skills`, `score_breakdown`, and `explanation`.
- `GET /recommendations/history` — View past recommendation snapshots.

## AI Career Agent & Persistent Memory
- `POST /agent/chat` — Run a LangGraph agent turn (`message`, optional `conversation_id`, `top_k`). Returns `reply`, `structured_output`, `tools_invoked`, `provider`, and `latency_ms`.
- `GET /agent/conversations` — List user conversations.
- `GET /agent/conversations/{conversation_id}` — Get messages for a conversation owned by the current user.
- `GET /agent/logs` — Inspect agent execution telemetry (`intent`, `tools_invoked`, `tool_success`, `latency_ms`).
- `GET /memory` — List user's active structured memories.
- `POST /memory` — Create or update a structured memory (`skill`, `role`, `location`, `salary`, `goal`, `note`).
- `DELETE /memory/{memory_id}` — Delete a user-owned memory record.

## Saved Jobs & Feedback (`/api/v1/feedback`)
- `GET /feedback/saved-jobs` — List saved jobs and application pipeline status.
- `POST /feedback/saved-jobs` — Save a job (`saved`, `applied`, `interviewing`, `offer`, `rejected`).
- `PATCH /feedback/saved-jobs/{saved_job_id}` — Update application status or notes.
- `DELETE /feedback/saved-jobs/{saved_job_id}` — Remove a saved job.
- `POST /feedback` — Record explicit feedback (`positive`, `negative`, `saved`, `dismissed`, `applied`).
- `GET /feedback` — List user's feedback history.

## Evaluation (`/api/v1/evaluation`)
- `POST /evaluation/run` — Execute the repeatable retrieval + agent + RAG grounding evaluation suite and persist metrics.
- `GET /evaluation/results` — List stored evaluation benchmark runs.
- `GET /evaluation/datasets` — View labelled evaluation datasets and test cases.
