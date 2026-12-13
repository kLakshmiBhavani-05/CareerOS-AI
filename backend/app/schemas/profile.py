"""Candidate profile, skills, and career preference Pydantic schemas."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import List, Optional
from pydantic import BaseModel, ConfigDict, Field


class CandidateSkillInput(BaseModel):
    skill_name: str = Field(..., min_length=1, max_length=120)
    proficiency: str = Field(default="intermediate", pattern="^(beginner|intermediate|advanced|expert)$")
    years_used: Optional[int] = Field(default=None, ge=0, le=50)


class CandidateSkillResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    skill_name: str
    skill_name_normalized: str
    proficiency: str
    years_used: Optional[int]


class CandidateProfileUpdate(BaseModel):
    headline: Optional[str] = Field(default=None, max_length=255)
    bio: Optional[str] = Field(default=None, max_length=4000)
    education: Optional[str] = Field(default=None, max_length=255)
    graduation_year: Optional[int] = Field(default=None, ge=1980, le=2035)
    years_of_experience: Optional[int] = Field(default=None, ge=0, le=60)
    current_location: Optional[str] = Field(default=None, max_length=255)
    resume_summary: Optional[str] = Field(default=None, max_length=6000)
    portfolio_url: Optional[str] = Field(default=None, max_length=500)
    github_url: Optional[str] = Field(default=None, max_length=500)
    linkedin_url: Optional[str] = Field(default=None, max_length=500)
    skills: Optional[List[CandidateSkillInput]] = None


class CandidateProfileResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    user_id: uuid.UUID
    headline: Optional[str] = None
    bio: Optional[str] = None
    education: Optional[str] = None
    graduation_year: Optional[int] = None
    years_of_experience: int
    current_location: Optional[str] = None
    resume_summary: Optional[str] = None
    portfolio_url: Optional[str] = None
    github_url: Optional[str] = None
    linkedin_url: Optional[str] = None
    skills: List[CandidateSkillResponse] = Field(default_factory=list)
    updated_at: datetime


class CareerPreferenceUpdate(BaseModel):
    preferred_roles: Optional[List[str]] = None
    preferred_locations: Optional[List[str]] = None
    remote_preference: Optional[str] = Field(default=None, pattern="^(any|remote|hybrid|onsite)$")
    experience_level: Optional[str] = Field(default=None, pattern="^(internship|entry_level|mid_level|senior)$")
    min_salary: Optional[int] = Field(default=None, ge=0, le=2000000)
    salary_currency: Optional[str] = Field(default=None, min_length=3, max_length=10)
    career_goals: Optional[str] = Field(default=None, max_length=3000)
    industries: Optional[List[str]] = None


class CareerPreferenceResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    user_id: uuid.UUID
    preferred_roles: List[str]
    preferred_locations: List[str]
    remote_preference: str
    experience_level: str
    min_salary: Optional[int] = None
    salary_currency: str
    career_goals: Optional[str] = None
    industries: List[str]
    updated_at: datetime
