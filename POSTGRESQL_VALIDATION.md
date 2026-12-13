# PostgreSQL Validation

## Status

**Not executed.**

Docker CLI was unavailable on the validation host. The configured `pgvector/pgvector:pg16` service could therefore not be started or queried.

## Implemented Configuration

- PostgreSQL image in [docker-compose.yml](/D:/CareerOS-AI/docker-compose.yml:1).
- `CREATE EXTENSION IF NOT EXISTS vector` in [0001_initial_schema.py](/D:/CareerOS-AI/backend/alembic/versions/0001_initial_schema.py:24).
- Cross-dialect vector type in [database.py](/D:/CareerOS-AI/backend/app/database.py:34).
- Native pgvector cosine-distance branch in [semantic_search.py](/D:/CareerOS-AI/backend/app/search/semantic_search.py:54).
- Alembic metadata bootstrap for PostgreSQL and SQLite.
- PostgreSQL connection pooling in [database.py](/D:/CareerOS-AI/backend/app/database.py:76).

## SQLite Validation

- SQLite integration tests: 13 passed.
- SQLite JSON-vector fallback: 384 dimensions and normalized vectors tested.
- 30 synthetic rows ingested and deduplicated.
- Incremental embeddings regenerated after job content changes.
- Transaction rollback behavior was not added to a dedicated final test.

## PostgreSQL Acceptance Checklist

Not marked complete until the following are actually measured:

- pgvector extension version.
- 16 expected tables match SQLAlchemy metadata.
- Foreign-key enforcement.
- 384-dimensional row storage.
- Native cosine retrieval.
- PostgreSQL hybrid search.
- Restart persistence.
- Rollback and database error behavior.
- Index verification.
- Query latency at 30, 100, 1,000, and 10,000 rows.

