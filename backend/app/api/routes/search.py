"""Hybrid and semantic job search routes."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from backend.app.database import get_db
from backend.app.schemas.job import SearchHit, SearchRequest, SearchResponse
from backend.app.search.hybrid_search import hybrid_search_jobs
from backend.app.services.job_service import job_to_response

router = APIRouter(prefix="/search", tags=["Search"])


@router.post("", response_model=SearchResponse)
def search_jobs(payload: SearchRequest, db: Session = Depends(get_db)):
    hits = hybrid_search_jobs(
        db,
        payload.query,
        mode=payload.mode,
        location=payload.location,
        role=payload.role,
        remote_type=payload.remote_type,
        experience_level=payload.experience_level,
        min_salary=payload.min_salary,
        top_k=payload.top_k,
        fusion=payload.fusion,
    )
    return SearchResponse(
        query=payload.query,
        mode=payload.mode,
        total_hits=len(hits),
        results=[
            SearchHit(
                job=job_to_response(h.job),
                semantic_score=h.semantic_score,
                keyword_score=h.keyword_score,
                combined_score=h.combined_score,
            )
            for h in hits
        ],
    )


@router.post("/semantic", response_model=SearchResponse)
def semantic_only_search(payload: SearchRequest, db: Session = Depends(get_db)):
    hits = hybrid_search_jobs(
        db,
        payload.query,
        mode="semantic",
        location=payload.location,
        role=payload.role,
        remote_type=payload.remote_type,
        experience_level=payload.experience_level,
        min_salary=payload.min_salary,
        top_k=payload.top_k,
    )
    return SearchResponse(
        query=payload.query,
        mode="semantic",
        total_hits=len(hits),
        results=[
            SearchHit(
                job=job_to_response(h.job),
                semantic_score=h.semantic_score,
                keyword_score=h.keyword_score,
                combined_score=h.combined_score,
            )
            for h in hits
        ],
    )
