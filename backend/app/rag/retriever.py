"""RAG Retriever: fetches relevant job records and builds grounded context blocks."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Optional

from sqlalchemy.orm import Session

from backend.app.models.job import Job
from backend.app.search.hybrid_search import HybridHit, hybrid_search_jobs


@dataclass
class RetrievedJobContext:
    job: Job
    score: float
    citation_id: str


def retrieve_job_context(
    db: Session,
    query: str,
    *,
    location: Optional[str] = None,
    remote_type: Optional[str] = None,
    experience_level: Optional[str] = None,
    min_salary: Optional[int] = None,
    top_k: int = 5,
) -> List[RetrievedJobContext]:
    hits: List[HybridHit] = hybrid_search_jobs(
        db,
        query,
        mode="hybrid",
        location=location,
        remote_type=remote_type,
        experience_level=experience_level,
        min_salary=min_salary,
        top_k=top_k,
    )
    contexts: List[RetrievedJobContext] = []
    for hit in hits:
        cid = hit.job.external_id or str(hit.job.id)[:8]
        contexts.append(RetrievedJobContext(job=hit.job, score=hit.combined_score, citation_id=cid))
    return contexts


def format_grounded_context(contexts: List[RetrievedJobContext]) -> str:
    """Format retrieved job records into strict source-attributed context for the LLM."""
    if not contexts:
        return "NO_MATCHING_JOB_RECORDS_FOUND"

    blocks: List[str] = []
    for idx, ctx in enumerate(contexts, start=1):
        j = ctx.job
        salary_str = (
            f"{j.salary_currency} {j.salary_min or '?'} - {j.salary_max or '?'}"
            if (j.salary_min or j.salary_max)
            else "Not specified"
        )
        skills_str = ", ".join(s.skill_name for s in j.skills) or "Not listed"
        blocks.append(
            f"[Record {idx} | ID={j.id} | ExternalID={ctx.citation_id}]\n"
            f"Title: {j.title}\n"
            f"Company: {j.company}\n"
            f"Location: {j.location} ({j.remote_type})\n"
            f"Experience Level: {j.experience_level} (min {j.min_years_experience} yrs)\n"
            f"Salary: {salary_str}\n"
            f"Skills: {skills_str}\n"
            f"URL: {j.application_url or 'N/A'}\n"
            f"SyntheticSample: {j.is_synthetic}\n"
            f"Description: {j.description}\n"
            f"Requirements: {j.requirements or 'N/A'}\n"
        )
    return "\n---\n".join(blocks)


def build_citations_from_contexts(contexts: List[RetrievedJobContext]) -> List[Dict[str, object]]:
    return [
        {
            "job_id": str(ctx.job.id),
            "external_id": ctx.job.external_id,
            "title": ctx.job.title,
            "company": ctx.job.company,
            "location": ctx.job.location,
            "application_url": ctx.job.application_url,
            "relevance_score": round(ctx.score, 4),
        }
        for ctx in contexts
    ]
