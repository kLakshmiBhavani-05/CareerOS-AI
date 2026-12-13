"""User registration, authentication, profile, and preference business logic."""

from __future__ import annotations

import uuid
from typing import Optional

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from backend.app.models.user import CandidateProfile, CandidateSkill, CareerPreference, User
from backend.app.schemas.auth import UserRegisterRequest
from backend.app.schemas.profile import CandidateProfileUpdate, CareerPreferenceUpdate
from backend.app.utils.security import hash_password, verify_password
from backend.app.utils.text import normalize_skill, normalize_whitespace


def register_user(db: Session, payload: UserRegisterRequest) -> User:
    existing = db.query(User).filter(User.email == payload.email.lower().strip()).first()
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
        )

    user = User(
        email=payload.email.lower().strip(),
        full_name=normalize_whitespace(payload.full_name),
        hashed_password=hash_password(payload.password),
    )
    db.add(user)
    db.flush()

    # Initialize empty profile and default preferences so downstream endpoints work immediately
    db.add(CandidateProfile(user_id=user.id, years_of_experience=0))
    db.add(CareerPreference(user_id=user.id))
    db.commit()
    db.refresh(user)
    return user


def authenticate_user(db: Session, email: str, password: str) -> Optional[User]:
    user = db.query(User).filter(User.email == email.lower().strip()).first()
    if not user or not verify_password(password, user.hashed_password):
        return None
    if not user.is_active:
        return None
    return user


def get_or_create_profile(db: Session, user_id: uuid.UUID) -> CandidateProfile:
    profile = db.query(CandidateProfile).filter(CandidateProfile.user_id == user_id).first()
    if not profile:
        profile = CandidateProfile(user_id=user_id, years_of_experience=0)
        db.add(profile)
        db.commit()
        db.refresh(profile)
    return profile


def update_candidate_profile(
    db: Session, user_id: uuid.UUID, payload: CandidateProfileUpdate
) -> CandidateProfile:
    profile = get_or_create_profile(db, user_id)
    update_data = payload.model_dump(exclude_unset=True, exclude={"skills"})
    for field, value in update_data.items():
        setattr(profile, field, value)

    if payload.skills is not None:
        db.query(CandidateSkill).filter(CandidateSkill.user_id == user_id).delete()
        seen_norms = set()
        for sk in payload.skills:
            norm = normalize_skill(sk.skill_name)
            if not norm or norm in seen_norms:
                continue
            seen_norms.add(norm)
            db.add(
                CandidateSkill(
                    user_id=user_id,
                    skill_name=normalize_whitespace(sk.skill_name),
                    skill_name_normalized=norm,
                    proficiency=sk.proficiency,
                    years_used=sk.years_used,
                )
            )

    db.commit()
    db.refresh(profile)
    return profile


def get_or_create_preferences(db: Session, user_id: uuid.UUID) -> CareerPreference:
    prefs = db.query(CareerPreference).filter(CareerPreference.user_id == user_id).first()
    if not prefs:
        prefs = CareerPreference(user_id=user_id)
        db.add(prefs)
        db.commit()
        db.refresh(prefs)
    return prefs


def update_career_preferences(
    db: Session, user_id: uuid.UUID, payload: CareerPreferenceUpdate
) -> CareerPreference:
    prefs = get_or_create_preferences(db, user_id)
    update_data = payload.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(prefs, field, value)
    db.commit()
    db.refresh(prefs)
    return prefs
