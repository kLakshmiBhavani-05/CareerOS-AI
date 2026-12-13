# CareerOS AI

**Autonomous Career Agent with Hybrid Semantic Job Discovery, Persistent Memory, Personalized Recommendation Ranking, Grounded RAG, and Automated LLM Evaluation.**

> Built as a production-minded full-stack AI engineering portfolio project showcasing LLM tool-calling agents, persistent memory, PostgreSQL + `pgvector`, semantic retrieval, explainable ranking, automated evaluation, Pytest verification, and Docker deployment.

---

## Architecture

```mermaid
flowchart LR
    UI["React 18 + Vite Dashboard"] -->|REST + JWT| API["FastAPI Backend"]
    API --> Agent["LangGraph Career Agent"]
    Agent --> Mem["Persistent Memory (agent_memories)"]
    Agent --> Tools["Validated Tool Layer"]
    Tools --> Search["Hybrid Search (pgvector + TF-IDF)"]
    Tools --> Rank["Explainable Recommender + Feedback Loop"]
    Tools --> RAG["Grounded RAG Citations"]
    Search --> DB[("PostgreSQL + pgvector")]
    Rank --> DB
    Ingestion["CSV / API Job Ingestion"] --> Embed["Sentence Transformers (384-d)"]
    Embed --> DB
    Eval["Evaluation Framework (P@K, MAP, NDCG@K)"] --> API
```

For deeper architectural details, see [docs/architecture.md](docs/architecture.md) and [docs/api_documentation.md](docs/api_documentation.md).

---

## Key Capabilities

1. **LangGraph AI Career Agent (`backend/app/agents/`)**: Stateful workflow (`load_memory` -> `extract_intent` -> `execute_tools` -> `synthesize_response`) with Pydantic-validated tools (`search_jobs`, `get_personalized_recommendations`, `save_job`, `update_preferences_memory`, `get_candidate_memory`, `delete_memory`) and structured JSON output.
2. **User-Isolated Persistent Memory**: Separates structured preference memories (`agent_memories`) from dialogue logs (`conversations`, `conversation_messages`), enforcing strict `user_id` ownership checks on every read/write/delete.
3. **Job Ingestion & Deduplication (`backend/app/services/job_ingestion.py`)**: Validates CSV/API payloads, normalizes titles and descriptions, extracts skills, deduplicates via `external_id` and SHA-256 `content_hash`, tracks expiry, and incrementally regenerates embeddings when content changes. Includes 30 clearly labelled **synthetic** sample listings in `data/sample_jobs.csv`.
4. **Hybrid Semantic + Keyword Search (`backend/app/search/`)**: Combines 384-dim `all-MiniLM-L6-v2` embeddings (stored in `pgvector` `Vector(384)` on PostgreSQL, with NumPy fallback on SQLite) and `scikit-learn` TF-IDF keyword retrieval with filters (`location`, `role`, `remote_type`, `experience_level`, `min_salary`).
5. **Explainable Personalized Recommendations (`backend/app/recommendations/`)**: Transparent weighted scoring across semantic relevance, skill compatibility, role match, experience, location, and salary, plus `tanh`-damped feedback personalization. Never uses protected demographic attributes and never presents alignment scores as hiring probabilities.
6. **Grounded RAG & Repeatable Evaluation (`backend/app/rag/`, `backend/app/evaluation/`)**: Refuses fabricated job listings when context is insufficient and measures Precision@K, Recall@K, MAP, NDCG@K, structured validity, tool success, groundedness, and latency.
7. **Full 11-Page React Dashboard (`frontend/`)**: Landing overview, Login/Registration, Candidate Profile, Career Preferences, AI Career Assistant, Semantic Job Search, Personalized Recommendations, Job Details, Saved Jobs, Application Tracker, and Evaluation & Monitoring Dashboard.

---

## Local Development Setup

### Prerequisites
- Python 3.10+
- Node.js 20+ and npm
- (Optional for production mode) Docker & Docker Compose or PostgreSQL 16 with `pgvector`

### 1. Backend Setup
```bash
python -m venv .venv
# Windows PowerShell:
.\.venv\Scripts\Activate.ps1
# macOS/Linux:
# source .venv/bin/activate

pip install -r requirements.txt
cp .env.example .env
alembic upgrade head
uvicorn backend.app.main:app --reload --port 8000
```
- FastAPI Swagger docs: `http://localhost:8000/docs`
- Health check: `http://localhost:8000/health`
- On first startup, `data/sample_jobs.csv` (30 clearly labelled synthetic jobs) is auto-ingested if the `jobs` table is empty.

### 2. Frontend Setup
```bash
cd frontend
npm install
npm run dev
```
Open `http://localhost:5173`.

### 3. Optional Real LLM Configuration
By default, `.env.example` runs in `LLM_PROVIDER=mock` (zero external API key required, deterministic fallback). To enable Gemini or OpenAI, set in `.env`:
```env
LLM_PROVIDER=gemini
GEMINI_API_KEY=your_key_here
GEMINI_MODEL=gemini-2.0-flash
```

---

## Docker Compose Deployment (PostgreSQL + pgvector + FastAPI + React)

```bash
cp .env.example .env
docker compose up --build -d
```
- Frontend UI: `http://localhost:3000`
- Backend API & Swagger: `http://localhost:8000/docs`
- PostgreSQL + `pgvector`: `localhost:5432`

---

## Testing & Evaluation Results

### Automated Test Suite
```bash
python -m pytest -v backend/tests
```
**Observed Test Report:** `11 passed in 8.37s` covering authentication, authorization/user isolation, profile & preference CRUD, CSV ingestion & deduplication, incremental embedding regeneration, semantic/keyword/hybrid search, recommendation explainability, feedback NDCG improvement, LangGraph tool execution, memory persistence, RAG insufficient-context handling, and evaluation pipeline execution.

### Measured Evaluation Metrics (K=5, `mock` + `deterministic-semantic-hash-384`)
See [docs/evaluation.md](docs/evaluation.md) for the full breakdown:
- **Precision@5**: `0.6286`
- **Recall@5**: `0.8357`
- **MAP**: `0.7869`
- **NDCG@5**: `0.8295`
- **Structured JSON Validity**: `100%`
- **Tool Execution Success**: `100%`
- **Groundedness Rate**: `100%`

---

## Known Limitations & Future Improvements
- **Local Test Environment**: Docker and local PostgreSQL were not present on the build host; SQLAlchemy + Alembic migrations were executed against SQLite locally while PostgreSQL + `pgvector` support is configured and ready via `docker-compose.yml` (`pgvector/pgvector:pg16`).
- **Sample Data**: Included job listings are synthetic samples (`is_synthetic=true`) for safe development and testing; live production deployments should connect permitted job board APIs (e.g., Greenhouse/Lever public boards or partner feeds).
- **Future Scope**: Cross-encoder reranking, streaming SSE token responses in the chat UI, resume PDF parsing, and GitHub Actions CI/CD workflows.
