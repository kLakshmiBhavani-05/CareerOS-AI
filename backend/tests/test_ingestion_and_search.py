"""Tests for job ingestion, deduplication, embedding updates, and semantic/hybrid search."""

import io
import os

from fastapi.testclient import TestClient

from backend.tests.conftest import register_and_login
from backend.app.search.embeddings import cosine_similarity, get_embedding_service
from backend.app.search.embeddings import EmbeddingService
from backend.app.config import get_settings


def test_hash_embedding_contract_dimensions_normalization_and_similarity():
    service = get_embedding_service()
    vectors = service.embed_batch(
        [
            "Python FastAPI PostgreSQL backend engineer",
            "Python FastAPI backend API developer",
            "Astronaut lunar mining pilot",
        ]
    )
    assert len(vectors) == 3
    assert all(len(vector) == 384 for vector in vectors)
    assert all(abs(sum(x * x for x in vector) - 1.0) < 1e-5 for vector in vectors)
    assert cosine_similarity(vectors[0], vectors[1]) > cosine_similarity(vectors[0], vectors[2])


def test_real_sentence_transformer_contract():
    old_provider = os.environ.get("EMBEDDING_PROVIDER")
    os.environ["EMBEDDING_PROVIDER"] = "sentence-transformers"
    os.environ["EMBEDDING_MODEL_NAME"] = "sentence-transformers/all-MiniLM-L6-v2"
    os.environ["EMBEDDING_ALLOW_FALLBACK"] = "false"
    get_settings.cache_clear()
    try:
        service = EmbeddingService()
        vectors = service.embed_batch(
            ["Python FastAPI backend", "Python API backend", "Astronaut lunar mining"]
        )
        assert len(vectors[0]) == 384
        assert all(abs(sum(x * x for x in vector) - 1.0) < 1e-5 for vector in vectors)
        assert cosine_similarity(vectors[0], vectors[1]) > cosine_similarity(vectors[0], vectors[2])
    finally:
        if old_provider is None:
            os.environ.pop("EMBEDDING_PROVIDER", None)
        else:
            os.environ["EMBEDDING_PROVIDER"] = old_provider
        os.environ.pop("EMBEDDING_MODEL_NAME", None)
        os.environ.pop("EMBEDDING_ALLOW_FALLBACK", None)
        get_settings.cache_clear()


def test_job_ingestion_deduplication_and_csv_upload(client: TestClient):
    headers = register_and_login(client, "ingestor@example.com", "Ingest Tester")

    # Sample dataset should already be loaded cleanly and be idempotent on re-run
    sample_resp = client.post("/api/v1/jobs/ingest/sample", headers=headers)
    assert sample_resp.status_code == 200
    summary = sample_resp.json()
    assert summary["total_processed"] == 30
    assert summary["duplicates_skipped"] == 30
    assert summary["created"] == 0

    # Upload custom CSV with 1 valid new job, 1 duplicate, and 1 invalid row
    csv_content = (
        "external_id,title,company,location,remote_type,experience_level,min_years_experience,salary_min,salary_max,salary_currency,employment_type,skills,description,requirements,application_url,source,is_synthetic\n"
        "SYN-901,Junior RAG Systems Engineer,TestLab AI,Remote,remote,entry_level,1,110000,135000,USD,full_time,\"Python,RAG,pgvector,FastAPI\",\"[SYNTHETIC] Build grounded RAG workflows and vector indexing.\",\"Python and SQL experience.\",https://example.invalid/901,unit_test,true\n"
        "SYN-901,Junior RAG Systems Engineer,TestLab AI,Remote,remote,entry_level,1,110000,135000,USD,full_time,\"Python,RAG,pgvector,FastAPI\",\"[SYNTHETIC] Build grounded RAG workflows and vector indexing.\",\"Python and SQL experience.\",https://example.invalid/901,unit_test,true\n"
        "SYN-BAD,,NoTitleCo,Remote,remote,entry_level,0,0,0,USD,full_time,Python,Short,None,,unit_test,true\n"
    )
    upload = client.post(
        "/api/v1/jobs/ingest/csv",
        headers=headers,
        files={"file": ("jobs.csv", io.BytesIO(csv_content.encode("utf-8")), "text/csv")},
    )
    assert upload.status_code == 200
    up_data = upload.json()
    assert up_data["total_processed"] == 3
    assert up_data["created"] == 1
    assert up_data["duplicates_skipped"] == 1
    assert len(up_data["errors"]) == 1


def test_semantic_keyword_and_hybrid_search(client: TestClient):
    # Hybrid search for semantic synonyms ("ML intern" -> machine learning / embeddings / AI)
    resp = client.post(
        "/api/v1/search",
        json={"query": "ML intern working on transformer embeddings and ranking", "mode": "hybrid", "top_k": 5},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["total_hits"] > 0
    titles = [hit["job"]["title"] for hit in data["results"]]
    assert any("Machine Learning" in t or "AI" in t or "NLP" in t or "Personalization" in t for t in titles)

    # Ensure no duplicate job IDs
    job_ids = [hit["job"]["id"] for hit in data["results"]]
    assert len(job_ids) == len(set(job_ids))

    # Semantic-only mode works
    sem = client.post(
        "/api/v1/search/semantic",
        json={"query": "backend python api sql database migrations", "top_k": 5},
    )
    assert sem.status_code == 200
    assert sem.json()["total_hits"] > 0

    # Filters work properly
    filtered = client.post(
        "/api/v1/search",
        json={
            "query": "Python engineer",
            "mode": "hybrid",
            "experience_level": "internship",
            "remote_type": "hybrid",
            "top_k": 10,
        },
    )
    assert filtered.status_code == 200
    for hit in filtered.json()["results"]:
        assert hit["job"]["experience_level"] == "internship"
        assert hit["job"]["remote_type"] == "hybrid"

    # Empty search result handling (impossible salary filter)
    empty = client.post(
        "/api/v1/search",
        json={"query": "Python", "mode": "hybrid", "min_salary": 9999999, "top_k": 5},
    )
    assert empty.status_code == 200
    assert empty.json()["total_hits"] == 0
    assert empty.json()["results"] == []


def test_incremental_job_update_regenerates_embedding(db_session):
    from datetime import datetime, timedelta, timezone
    from backend.app.schemas.job import JobCreateRequest
    from backend.app.services.job_ingestion import mark_expired_jobs, upsert_job_record

    req1 = JobCreateRequest(
        external_id="SYN-INC-01",
        title="Backend Intern",
        company="UpdateTest Co",
        location="Remote",
        remote_type="remote",
        experience_level="internship",
        skills=["Python", "SQL"],
        description="[SYNTHETIC] Build backend REST services in Python.",
    )
    job1, act1 = upsert_job_record(db_session, req1, regenerate_embedding=True)
    assert act1 == "created"
    old_hash = job1.embedding_record.text_hash
    old_vec = list(job1.embedding_record.embedding)

    # Identical payload is skipped as duplicate
    _, act_dup = upsert_job_record(db_session, req1, regenerate_embedding=True)
    assert act_dup == "duplicate"

    # Updated description/skills triggers incremental update + embedding regeneration
    req2 = JobCreateRequest(
        external_id="SYN-INC-01",
        title="AI Agent & RAG Intern",
        company="UpdateTest Co",
        location="Remote",
        remote_type="remote",
        experience_level="internship",
        skills=["Python", "LangGraph", "pgvector", "RAG"],
        description="[SYNTHETIC] Architect LangGraph multi-step agents and pgvector RAG retrieval pipelines.",
    )
    job2, act2 = upsert_job_record(db_session, req2, regenerate_embedding=True)
    assert act2 == "updated"
    assert job2.embedding_record.text_hash != old_hash
    assert job2.embedding_record.embedding != old_vec

    # Expired job marking deactivates expired listings
    job2.expires_at = datetime.now(timezone.utc) - timedelta(days=1)
    db_session.commit()
    expired_count = mark_expired_jobs(db_session)
    assert expired_count >= 1
    db_session.refresh(job2)
    assert job2.is_active is False

