"""Hybrid search combining TF-IDF keyword retrieval and dense semantic vector similarity."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity as sk_cosine_similarity
from sqlalchemy.orm import Session, joinedload

from backend.app.models.job import Job
from backend.app.search.semantic_search import _apply_job_filters, semantic_search_jobs
from backend.app.utils.text import normalize_text


@dataclass
class HybridHit:
    job: Job
    semantic_score: float
    keyword_score: float
    combined_score: float


def keyword_search_jobs(
    db: Session,
    query_text: str,
    *,
    location: Optional[str] = None,
    role: Optional[str] = None,
    remote_type: Optional[str] = None,
    experience_level: Optional[str] = None,
    min_salary: Optional[int] = None,
    top_k: int = 20,
) -> List[Tuple[Job, float]]:
    """Compute TF-IDF + exact token/skill match score across filtered jobs."""
    if not query_text or not query_text.strip():
        return []

    sql_query = db.query(Job).options(joinedload(Job.skills))
    sql_query = _apply_job_filters(
        sql_query,
        location=location,
        role=role,
        remote_type=remote_type,
        experience_level=experience_level,
        min_salary=min_salary,
    )
    jobs = sql_query.all()
    if not jobs:
        return []

    docs = []
    for job in jobs:
        skills_str = " ".join(s.skill_name for s in job.skills)
        docs.append(
            normalize_text(
                f"{job.title} {job.title} {job.company} {skills_str} {skills_str} {job.description} {job.requirements or ''}"
            )
        )

    cleaned_query = normalize_text(query_text)
    if not cleaned_query:
        return []

    vectorizer = TfidfVectorizer(ngram_range=(1, 2), min_df=1, stop_words="english")
    try:
        matrix = vectorizer.fit_transform(docs + [cleaned_query])
        sims = sk_cosine_similarity(matrix[-1], matrix[:-1]).flatten()
    except ValueError:
        sims = [0.0] * len(jobs)

    query_tokens = set(cleaned_query.split())
    scored: List[Tuple[Job, float]] = []
    for idx, job in enumerate(jobs):
        tfidf_sim = float(sims[idx])
        skill_tokens = {s.skill_name_normalized for s in job.skills}
        title_tokens = set(job.title_normalized.split())
        exact_overlap = len(query_tokens & (skill_tokens | title_tokens))
        overlap_bonus = min(0.35, exact_overlap * 0.1)
        score = min(1.0, tfidf_sim + overlap_bonus)
        if score > 0.0:
            scored.append((job, score))

    scored.sort(key=lambda item: item[1], reverse=True)
    return scored[:top_k]


def hybrid_search_jobs(
    db: Session,
    query_text: str,
    *,
    mode: str = "hybrid",
    location: Optional[str] = None,
    role: Optional[str] = None,
    remote_type: Optional[str] = None,
    experience_level: Optional[str] = None,
    min_salary: Optional[int] = None,
    top_k: int = 10,
    semantic_weight: float = 0.6,
    fusion: str = "weighted",
) -> List[HybridHit]:
    """Execute semantic, keyword, or weighted hybrid retrieval with deduplication."""
    if not query_text or not query_text.strip():
        return []

    candidate_pool = max(top_k * 3, 25)
    semantic_map: Dict[str, Tuple[Job, float]] = {}
    keyword_map: Dict[str, Tuple[Job, float]] = {}

    if mode in ("semantic", "hybrid"):
        for job, score in semantic_search_jobs(
            db,
            query_text,
            location=location,
            role=role,
            remote_type=remote_type,
            experience_level=experience_level,
            min_salary=min_salary,
            top_k=candidate_pool,
        ):
            semantic_map[str(job.id)] = (job, score)

    if mode in ("keyword", "hybrid"):
        for job, score in keyword_search_jobs(
            db,
            query_text,
            location=location,
            role=role,
            remote_type=remote_type,
            experience_level=experience_level,
            min_salary=min_salary,
            top_k=candidate_pool,
        ):
            keyword_map[str(job.id)] = (job, score)

    all_ids = set(semantic_map.keys()) | set(keyword_map.keys())
    if not all_ids:
        return []

    hits: List[HybridHit] = []
    seen_hashes = set()
    for job_id_str in all_ids:
        job = semantic_map[job_id_str][0] if job_id_str in semantic_map else keyword_map[job_id_str][0]
        if job.content_hash in seen_hashes:
            continue
        seen_hashes.add(job.content_hash)

        sem_score = semantic_map[job_id_str][1] if job_id_str in semantic_map else 0.0
        kw_score = keyword_map[job_id_str][1] if job_id_str in keyword_map else 0.0

        if mode == "semantic":
            combined = sem_score
        elif mode == "keyword":
            combined = kw_score
        else:
            if fusion == "rrf":
                semantic_rank = semantic_map.keys()
                keyword_rank = keyword_map.keys()
                sem_position = list(semantic_rank).index(job_id_str) + 1 if job_id_str in semantic_rank else None
                kw_position = list(keyword_rank).index(job_id_str) + 1 if job_id_str in keyword_rank else None
                rrf_k = 60.0
                combined = (
                    (1.0 / (rrf_k + sem_position) if sem_position else 0.0)
                    + (1.0 / (rrf_k + kw_position) if kw_position else 0.0)
                )
                combined = round(combined * 1000.0, 4)
            else:
                combined = semantic_weight * sem_score + (1.0 - semantic_weight) * kw_score

        hits.append(
            HybridHit(
                job=job,
                semantic_score=round(sem_score, 4),
                keyword_score=round(kw_score, 4),
                combined_score=round(combined, 4),
            )
        )

    hits.sort(key=lambda h: h.combined_score, reverse=True)
    return hits[:top_k]
