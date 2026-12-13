"""Semantic vector similarity search backed by pgvector (PostgreSQL) or NumPy cosine search (SQLite)."""

from __future__ import annotations

from typing import List, Optional, Tuple

from sqlalchemy.orm import Session, joinedload

from backend.app.models.job import Job, JobEmbedding
from backend.app.search.embeddings import cosine_similarity, get_embedding_service


def _apply_job_filters(
    query,
    *,
    location: Optional[str] = None,
    role: Optional[str] = None,
    remote_type: Optional[str] = None,
    experience_level: Optional[str] = None,
    min_salary: Optional[int] = None,
):
    query = query.filter(Job.is_active.is_(True))
    if location:
        loc = location.strip()
        if loc.lower() == "remote":
            query = query.filter((Job.remote_type == "remote") | (Job.location.ilike("%remote%")))
        else:
            query = query.filter(Job.location.ilike(f"%{loc}%"))
    if role:
        query = query.filter(Job.title.ilike(f"%{role.strip()}%"))
    if remote_type:
        query = query.filter(Job.remote_type == remote_type)
    if experience_level:
        query = query.filter(Job.experience_level == experience_level)
    if min_salary is not None:
        # Include jobs where max salary meets target or min salary meets target (skip unknown salary only if filtered? keep unknown? Better: require salary_max >= min_salary OR salary_min >= min_salary)
        query = query.filter(
            (Job.salary_max >= min_salary) | (Job.salary_min >= min_salary)
        )
    return query


def semantic_search_jobs(
    db: Session,
    query_text: str,
    *,
    location: Optional[str] = None,
    role: Optional[str] = None,
    remote_type: Optional[str] = None,
    experience_level: Optional[str] = None,
    min_salary: Optional[int] = None,
    top_k: int = 10,
) -> List[Tuple[Job, float]]:
    """Retrieve active jobs ordered by cosine similarity to the query embedding."""
    if not query_text or not query_text.strip():
        return []

    emb_service = get_embedding_service()
    query_vec = emb_service.embed_text(query_text)

    dialect_name = db.bind.dialect.name if db.bind is not None else "sqlite"

    if dialect_name == "postgresql":
        # Native pgvector cosine distance (<=>)
        distance_expr = JobEmbedding.embedding.cosine_distance(query_vec)
        sql_query = (
            db.query(Job, (1.0 - distance_expr).label("similarity"))
            .join(JobEmbedding, Job.id == JobEmbedding.job_id)
            .options(joinedload(Job.skills))
        )
        sql_query = _apply_job_filters(
            sql_query,
            location=location,
            role=role,
            remote_type=remote_type,
            experience_level=experience_level,
            min_salary=min_salary,
        )
        rows = sql_query.order_by(distance_expr.asc()).limit(top_k).all()
        return [(job, max(0.0, min(1.0, float(sim)))) for job, sim in rows]

    # SQLite / generic fallback: load filtered jobs with embeddings and score in Python/NumPy
    sql_query = (
        db.query(Job)
        .join(JobEmbedding, Job.id == JobEmbedding.job_id)
        .options(joinedload(Job.skills), joinedload(Job.embedding_record))
    )
    sql_query = _apply_job_filters(
        sql_query,
        location=location,
        role=role,
        remote_type=remote_type,
        experience_level=experience_level,
        min_salary=min_salary,
    )
    candidates = sql_query.all()
    scored: List[Tuple[Job, float]] = []
    for job in candidates:
        if not job.embedding_record:
            continue
        sim = cosine_similarity(query_vec, job.embedding_record.embedding)
        # Map cosine [-1, 1] -> [0, 1] softly while preserving ordering
        norm_sim = max(0.0, min(1.0, sim))
        scored.append((job, norm_sim))

    scored.sort(key=lambda item: item[1], reverse=True)
    return scored[:top_k]
