# Resume Claims Verification

## Supported Claims

- **FastAPI backend:** implemented and covered by TestClient integration tests.
- **LangGraph four-node workflow:** implemented and retained.
- **Persistent, user-isolated memory:** tested through memory recall, deletion, and cross-user isolation.
- **SQLAlchemy models and migrations:** SQLite migration/table bootstrap and 13-test suite pass.
- **Sentence Transformers support:** real model loaded and validated.
- **384-dimensional embeddings:** validated for hash and real MiniLM backends.
- **Hybrid semantic and TF-IDF retrieval:** implemented and API-tested.
- **Reciprocal rank fusion:** implemented and benchmarked as an optional method.
- **Explainable recommendations:** tested for score breakdown and missing/matched skills.
- **RAG citations and insufficient-context refusal:** tested in mock mode.
- **PostgreSQL/pgvector configuration:** implemented in source and Docker Compose, but not runtime-validated.
- **Docker deployment:** configuration exists; Docker was unavailable for validation.
- **Automated evaluation:** implemented with P@K, R@K, MAP, NDCG@K, grounding, tool success, and validity metrics.

## Claims That Require Qualification

- Do not claim real Sentence Transformer model quality without synthetic benchmark context.
- Do not claim PostgreSQL performance or pgvector correctness until Docker/PostgreSQL tests execute.
- Do not claim real-provider grounding until Gemini/OpenAI credentials and live evaluations are available.
- Do not claim production-ready status solely from tests.
- Do not describe alignment scores as hiring probability.

## Verified Startup Commands

```powershell
python -m venv .venv
.\\.venv\\Scripts\\Activate.ps1
pip install -r requirements.txt
alembic upgrade head
uvicorn backend.app.main:app --reload --port 8000
```

```powershell
cd frontend
npm install
npm run dev
```

```powershell
docker compose up --build -d
```

Docker Compose could not be executed on this host because Docker is unavailable.
