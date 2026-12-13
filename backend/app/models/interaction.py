"""SQLAlchemy ORM models for saved jobs, user feedback, and recommendation history."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from sqlalchemy import DateTime, Float, ForeignKey, Index, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from backend.app.database import Base, JSONType, UUIDType


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class SavedJob(Base):
    __tablename__ = "saved_jobs"
    __table_args__ = (
        UniqueConstraint("user_id", "job_id", name="uq_saved_job_user_job"),
        Index("ix_saved_jobs_user_status", "user_id", "application_status"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUIDType(), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUIDType(), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    job_id: Mapped[uuid.UUID] = mapped_column(
        UUIDType(), ForeignKey("jobs.id", ondelete="CASCADE"), nullable=False, index=True
    )
    application_status: Mapped[str] = mapped_column(
        String(40), default="saved", nullable=False
    )  # saved, applied, interviewing, offer, rejected
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False)


class JobFeedback(Base):
    __tablename__ = "job_feedback"
    __table_args__ = (
        Index("ix_job_feedback_user_job", "user_id", "job_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUIDType(), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUIDType(), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    job_id: Mapped[uuid.UUID] = mapped_column(
        UUIDType(), ForeignKey("jobs.id", ondelete="CASCADE"), nullable=False, index=True
    )
    feedback_type: Mapped[str] = mapped_column(String(40), nullable=False)  # positive, negative, saved, dismissed, applied
    signal_weight: Mapped[float] = mapped_column(Float, default=1.0, nullable=False)
    reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class RecommendationHistory(Base):
    __tablename__ = "recommendation_history"
    __table_args__ = (
        Index("ix_rec_history_user_created", "user_id", "created_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUIDType(), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUIDType(), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    job_id: Mapped[uuid.UUID] = mapped_column(
        UUIDType(), ForeignKey("jobs.id", ondelete="CASCADE"), nullable=False, index=True
    )
    query_context: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    score: Mapped[float] = mapped_column(Float, nullable=False)
    score_breakdown: Mapped[Dict[str, Any]] = mapped_column(JSONType(), default=dict, nullable=False)
    matched_skills: Mapped[List[str]] = mapped_column(JSONType(), default=list, nullable=False)
    missing_skills: Mapped[List[str]] = mapped_column(JSONType(), default=list, nullable=False)
    explanation: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
