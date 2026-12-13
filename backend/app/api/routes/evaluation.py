"""Evaluation execution, results history, and dataset routes."""

from __future__ import annotations

from typing import List

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from backend.app.database import get_db
from backend.app.evaluation.llm_eval import ensure_default_evaluation_dataset, run_evaluation_suite
from backend.app.models.evaluation import EvaluationDataset, EvaluationResult
from backend.app.models.user import User
from backend.app.schemas.evaluation import EvaluationResultResponse, EvaluationRunRequest
from backend.app.utils.security import get_current_user

router = APIRouter(prefix="/evaluation", tags=["LLM & Retrieval Evaluation"])


@router.post("/run", response_model=EvaluationResultResponse)
def trigger_evaluation(
    payload: EvaluationRunRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return run_evaluation_suite(
        db,
        current_user.id,
        run_name=payload.run_name,
        prompt_version=payload.prompt_version,
        k_value=payload.k_value,
        use_agent_eval=payload.use_agent_eval,
    )


@router.get("/results", response_model=List[EvaluationResultResponse])
def list_evaluation_results(db: Session = Depends(get_db)):
    return (
        db.query(EvaluationResult)
        .order_by(EvaluationResult.created_at.desc())
        .limit(50)
        .all()
    )


@router.get("/datasets")
def list_evaluation_datasets(db: Session = Depends(get_db)):
    ensure_default_evaluation_dataset(db)
    datasets = db.query(EvaluationDataset).order_by(EvaluationDataset.created_at.desc()).all()
    return [
        {
            "id": str(d.id),
            "name": d.name,
            "description": d.description,
            "cases_count": d.cases_count,
            "test_cases": d.test_cases,
            "created_at": d.created_at,
        }
        for d in datasets
    ]
