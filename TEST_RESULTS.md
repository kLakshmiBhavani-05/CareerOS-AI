# Test Results

## Final Backend Suite

Command:

```powershell
.\\.venv\\Scripts\\python.exe -m pytest -v backend/tests
```

Result:

- **13 passed**
- 2 dependency deprecation warnings
- Duration: 15.54 seconds

## Added Tests

- Hash embeddings: exactly 384 dimensions.
- Hash embeddings: unit normalization.
- Hash embedding similarity ordering.
- Real `sentence-transformers/all-MiniLM-L6-v2`: 384 dimensions.
- Real embedding normalization.
- Real embedding similarity ordering.

## Existing Tests Preserved

All original tests remain:

- Agent memory, isolation, and RAG.
- Authentication and profile CRUD.
- Retrieval metric calculations.
- Evaluation API.
- Job ingestion and search.
- Recommendation feedback and NDCG.
- CSV deduplication and embedding refresh.

## Frontend

```powershell
cd frontend
npm run build
```

Result: passed in 1.18 seconds.

## Skipped or Unavailable

- Docker Compose validation: Docker CLI unavailable.
- PostgreSQL pgvector integration: unavailable.
- Real Gemini/OpenAI suite: credentials unavailable.
- 10,000-record benchmark: not run.

