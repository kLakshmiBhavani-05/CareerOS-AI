"""Personalized job recommendation routes."""

from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from backend.app.database import get_db
from backend.app.models.interaction import RecommendationHistory
from backend.app.models.user import User
from backend.app.recommendations.ranking import (
    DEFAULT_SCORING_WEIGHTS,
    generate_personalized_recommendations,
)
from backend.app.schemas.job import RecommendationResponse
from backend.app.utils.security import get_current_user

router = APIRouter(prefix="/recommendations", tags=["Personalized Recommendations"])


@router.get("", response_model=RecommendationResponse)
def get_recommendations(
    query_context: Optional[str] = Query(default=None),
    top_k: int = Query(default=10, ge=1, le=50),
    exclude_dismissed: bool = Query(default=True),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    items = generate_personalized_recommendations(
        db,
        current_user.id,
        query_context=query_context,
        top_k=top_k,
        persist_history=True,
        exclude_dismissed=exclude_dismissed,
    )
    return RecommendationResponse(
        user_id=current_user.id,
        total=len(items),
        scoring_weights={
            **DEFAULT_SCORING_WEIGHTS,
            "note": "Alignment score (0.0-1.0) reflecting profile & preference match; not a hiring probability.",
        },
        recommendations=items,
    )


@router.get("/history")
def get_recommendation_history(
    limit: int = Query(default=25, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rows = (
        db.query(RecommendationHistory)
        .filter(RecommendationHistory.user_id == current_user.id)
        .order_by(RecommendationHistory.created_at.desc())
        .limit(limit)
        .all()
    )
    return [
        {
            "id": str(r.id),
            "job_id": str(r.job_id),
            "score": r.score,
            "score_breakdown": r.score_breakdown,
            "matched_skills": r.matched_skills,
            "missing_skills": r.missing_skills,
            "explanation": r.explanation,
            "created_at": r.created_at,
        }
        for r in rows
    ]
