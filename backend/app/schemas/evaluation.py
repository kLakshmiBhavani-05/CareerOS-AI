"""Evaluation dataset and evaluation metrics Pydantic schemas."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any, Dict, Optional
from pydantic import BaseModel, ConfigDict, Field


class EvaluationRunRequest(BaseModel):
    run_name: str = Field(default="benchmark-run", min_length=1, max_length=150)
    prompt_version: str = Field(default="v1", max_length=80)
    k_value: int = Field(default=5, ge=1, le=20)
    use_agent_eval: bool = True


class EvaluationResultResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    dataset_id: Optional[uuid.UUID] = None
    run_name: str
    prompt_version: str
    model_name: str
    k_value: int
    precision_at_k: float
    recall_at_k: float
    mean_average_precision: float
    ndcg_at_k: float
    structured_validity_rate: float
    tool_execution_success_rate: float
    groundedness_rate: float
    avg_latency_ms: float
    details: Dict[str, Any] = Field(default_factory=dict)
    created_at: datetime
