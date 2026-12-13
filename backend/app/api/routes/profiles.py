"""Candidate profile and technical skills management routes."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from backend.app.database import get_db
from backend.app.models.user import CandidateSkill, User
from backend.app.schemas.profile import CandidateProfileResponse, CandidateProfileUpdate, CandidateSkillResponse
from backend.app.services.user_service import get_or_create_profile, update_candidate_profile
from backend.app.utils.security import get_current_user

router = APIRouter(prefix="/profiles", tags=["Candidate Profiles"])


@router.get("/me", response_model=CandidateProfileResponse)
def get_my_profile(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    profile = get_or_create_profile(db, current_user.id)
    skills = db.query(CandidateSkill).filter(CandidateSkill.user_id == current_user.id).all()
    return CandidateProfileResponse(
        id=profile.id,
        user_id=profile.user_id,
        headline=profile.headline,
        bio=profile.bio,
        education=profile.education,
        graduation_year=profile.graduation_year,
        years_of_experience=profile.years_of_experience,
        current_location=profile.current_location,
        resume_summary=profile.resume_summary,
        portfolio_url=profile.portfolio_url,
        github_url=profile.github_url,
        linkedin_url=profile.linkedin_url,
        skills=[CandidateSkillResponse.model_validate(s) for s in skills],
        updated_at=profile.updated_at,
    )


@router.put("/me", response_model=CandidateProfileResponse)
def update_my_profile(
    payload: CandidateProfileUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    profile = update_candidate_profile(db, current_user.id, payload)
    skills = db.query(CandidateSkill).filter(CandidateSkill.user_id == current_user.id).all()
    return CandidateProfileResponse(
        id=profile.id,
        user_id=profile.user_id,
        headline=profile.headline,
        bio=profile.bio,
        education=profile.education,
        graduation_year=profile.graduation_year,
        years_of_experience=profile.years_of_experience,
        current_location=profile.current_location,
        resume_summary=profile.resume_summary,
        portfolio_url=profile.portfolio_url,
        github_url=profile.github_url,
        linkedin_url=profile.linkedin_url,
        skills=[CandidateSkillResponse.model_validate(s) for s in skills],
        updated_at=profile.updated_at,
    )
