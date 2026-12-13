"""SQLAlchemy ORM models for LLM and retrieval evaluation datasets and results."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from sqlalchemy import DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from backend.app.database import Base, JSONType, UUIDType


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class EvaluationDataset(Base):
    __tablename__ = "evaluation_datasets"

    id: Mapped[uuid.UUID] = mapped_column(UUIDType(), primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(150), unique=True, nullable=False, index=True)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    cases_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    test_cases: Mapped[List[Dict[str, Any]]] = mapped_column(JSONType(), default=list, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class EvaluationResult(Base):
    __tablename__ = "evaluation_results"

    id: Mapped[uuid.UUID] = mapped_column(UUIDType(), primary_key=True, default=uuid.uuid4)
    dataset_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUIDType(), ForeignKey("evaluation_datasets.id", ondelete="SET NULL"), nullable=True, index=True
    )
    run_name: Mapped[str] = mapped_column(String(150), nullable=False)
    prompt_version: Mapped[str] = mapped_column(String(80), default="v1", nullable=False)
    model_name: Mapped[str] = mapped_column(String(120), default="mock", nullable=False)
    k_value: Mapped[int] = mapped_column(Integer, default=5, nullable=False)
    precision_at_k: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    recall_at_k: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    mean_average_precision: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    ndcg_at_k: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    structured_validity_rate: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    tool_execution_success_rate: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    groundedness_rate: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    avg_latency_ms: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    details: Mapped[Dict[str, Any]] = mapped_column(JSONType(), default=dict, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
