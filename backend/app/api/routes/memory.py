"""User-scoped structured memory management routes."""

from __future__ import annotations

import uuid
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from backend.app.agents.memory import delete_memory, list_user_memories, upsert_memory
from backend.app.database import get_db
from backend.app.models.user import User
from backend.app.schemas.agent import MemoryResponse, MemoryUpsertRequest
from backend.app.utils.security import get_current_user

router = APIRouter(prefix="/memory", tags=["Persistent Memory"])


@router.get("", response_model=List[MemoryResponse])
def get_memories(
    memory_type: Optional[str] = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return list_user_memories(db, current_user.id, memory_type=memory_type)


@router.post("", response_model=MemoryResponse, status_code=status.HTTP_201_CREATED)
def create_or_update_memory(
    payload: MemoryUpsertRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return upsert_memory(
        db,
        current_user.id,
        memory_type=payload.memory_type,
        memory_key=payload.memory_key,
        memory_value=payload.memory_value,
        confidence=payload.confidence,
        source="user_explicit",
    )


@router.delete("/{memory_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_memory(
    memory_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    deleted = delete_memory(db, current_user.id, memory_id)
    if not deleted:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Memory item not found")
    return None
