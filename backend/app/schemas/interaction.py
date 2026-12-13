"""Saved jobs, application tracking, and feedback Pydantic schemas."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Optional
from pydantic import BaseModel, ConfigDict, Field

from backend.app.schemas.job import JobResponse


class SaveJobRequest(BaseModel):
    job_id: uuid.UUID
    application_status: str = Field(
        default="saved",
        pattern="^(saved|applied|interviewing|offer|rejected)$",
    )
    notes: Optional[str] = Field(default=None, max_length=2000)


class UpdateSavedJobStatusRequest(BaseModel):
    application_status: str = Field(
        ...,
        pattern="^(saved|applied|interviewing|offer|rejected)$",
    )
    notes: Optional[str] = Field(default=None, max_length=2000)


class SavedJobResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    job_id: uuid.UUID
    application_status: str
    notes: Optional[str] = None
    created_at: datetime
    updated_at: datetime
    job: Optional[JobResponse] = None


class JobFeedbackRequest(BaseModel):
    job_id: uuid.UUID
    feedback_type: str = Field(
        ...,
        pattern="^(positive|negative|saved|dismissed|applied)$",
    )
    reason: Optional[str] = Field(default=None, max_length=1000)


class JobFeedbackResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    job_id: uuid.UUID
    feedback_type: str
    signal_weight: float
    reason: Optional[str] = None
    created_at: datetime
