"""Job, search, and recommendation Pydantic schemas."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, ConfigDict, Field


class JobCreateRequest(BaseModel):
    external_id: Optional[str] = Field(default=None, max_length=120)
    title: str = Field(..., min_length=2, max_length=255)
    company: str = Field(..., min_length=1, max_length=255)
    location: str = Field(..., min_length=1, max_length=255)
    remote_type: str = Field(default="onsite", pattern="^(remote|hybrid|onsite)$")
    experience_level: str = Field(default="entry_level", pattern="^(internship|entry_level|mid_level|senior)$")
    min_years_experience: int = Field(default=0, ge=0, le=30)
    salary_min: Optional[int] = Field(default=None, ge=0)
    salary_max: Optional[int] = Field(default=None, ge=0)
    salary_currency: str = Field(default="USD", max_length=10)
    employment_type: str = Field(default="full_time", max_length=50)
    skills: List[str] = Field(default_factory=list)
    description: str = Field(..., min_length=10)
    requirements: Optional[str] = None
    application_url: Optional[str] = Field(default=None, max_length=500)
    source: str = Field(default="manual_api", max_length=100)
    is_synthetic: bool = True


class JobResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    external_id: Optional[str] = None
    title: str
    company: str
    location: str
    remote_type: str
    experience_level: str
    min_years_experience: int
    salary_min: Optional[int] = None
    salary_max: Optional[int] = None
    salary_currency: str
    employment_type: str
    description: str
    requirements: Optional[str] = None
    application_url: Optional[str] = None
    source: str
    is_synthetic: bool
    is_active: bool
    skills: List[str] = Field(default_factory=list)
    last_updated_at: datetime


class JobIngestionSummary(BaseModel):
    total_processed: int
    created: int
    updated: int
    duplicates_skipped: int
    errors: List[str] = Field(default_factory=list)


class SearchRequest(BaseModel):
    query: str = Field(..., min_length=0, max_length=1000)
    mode: str = Field(default="hybrid", pattern="^(semantic|keyword|hybrid)$")
    location: Optional[str] = None
    role: Optional[str] = None
    remote_type: Optional[str] = Field(default=None, pattern="^(remote|hybrid|onsite)$")
    experience_level: Optional[str] = Field(default=None, pattern="^(internship|entry_level|mid_level|senior)$")
    min_salary: Optional[int] = Field(default=None, ge=0)
    top_k: int = Field(default=10, ge=1, le=50)
    fusion: str = Field(default="weighted", pattern="^(weighted|rrf)$")


class SearchHit(BaseModel):
    job: JobResponse
    semantic_score: float
    keyword_score: float
    combined_score: float


class SearchResponse(BaseModel):
    query: str
    mode: str
    total_hits: int
    results: List[SearchHit]


class RecommendationItem(BaseModel):
    job_id: uuid.UUID
    external_id: Optional[str] = None
    title: str
    company: str
    description: str
    location: str
    remote_type: str
    experience_level: str
    salary_min: Optional[int] = None
    salary_max: Optional[int] = None
    salary_currency: str
    application_url: Optional[str] = None
    is_synthetic: bool
    required_skills: List[str]
    matched_skills: List[str]
    missing_skills: List[str]
    recommendation_score: float = Field(..., ge=0.0, le=1.0)
    score_breakdown: Dict[str, float]
    explanation: str


class RecommendationResponse(BaseModel):
    user_id: uuid.UUID
    total: int
    scoring_weights: Dict[str, Any]
    recommendations: List[RecommendationItem]
