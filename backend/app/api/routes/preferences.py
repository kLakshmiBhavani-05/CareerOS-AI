"""Career preferences routes."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from backend.app.database import get_db
from backend.app.models.user import User
from backend.app.schemas.profile import CareerPreferenceResponse, CareerPreferenceUpdate
from backend.app.services.user_service import get_or_create_preferences, update_career_preferences
from backend.app.utils.security import get_current_user

router = APIRouter(prefix="/preferences", tags=["Career Preferences"])


@router.get("/me", response_model=CareerPreferenceResponse)
def get_my_preferences(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return get_or_create_preferences(db, current_user.id)


@router.put("/me", response_model=CareerPreferenceResponse)
def update_my_preferences(
    payload: CareerPreferenceUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return update_career_preferences(db, current_user.id, payload)
