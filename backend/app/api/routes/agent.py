"""AI Career Agent conversation and execution log routes."""

from __future__ import annotations

import uuid
from typing import List

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session, joinedload

from backend.app.agents.career_agent import list_user_conversations, run_career_agent_turn
from backend.app.database import get_db
from backend.app.models.agent import AgentExecutionLog, Conversation
from backend.app.models.user import User
from backend.app.schemas.agent import AgentChatRequest, AgentChatResponse, ConversationResponse
from backend.app.utils.security import get_current_user

router = APIRouter(prefix="/agent", tags=["AI Career Agent"])


@router.post("/chat", response_model=AgentChatResponse)
def chat_with_agent(
    payload: AgentChatRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return run_career_agent_turn(
        db,
        current_user.id,
        payload.message,
        conversation_id=payload.conversation_id,
        top_k=payload.top_k,
    )


@router.get("/conversations", response_model=List[ConversationResponse])
def get_conversations(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return list_user_conversations(db, current_user.id)


@router.get("/conversations/{conversation_id}", response_model=ConversationResponse)
def get_conversation_detail(
    conversation_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    conv = (
        db.query(Conversation)
        .options(joinedload(Conversation.messages))
        .filter(Conversation.id == conversation_id, Conversation.user_id == current_user.id)
        .first()
    )
    if not conv:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Conversation not found")
    return conv


@router.get("/logs")
def get_agent_execution_logs(
    limit: int = Query(default=25, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    logs = (
        db.query(AgentExecutionLog)
        .filter(AgentExecutionLog.user_id == current_user.id)
        .order_by(AgentExecutionLog.created_at.desc())
        .limit(limit)
        .all()
    )
    return [
        {
            "id": str(log.id),
            "conversation_id": str(log.conversation_id) if log.conversation_id else None,
            "user_query": log.user_query,
            "intent": log.intent,
            "tools_invoked": log.tools_invoked,
            "tool_success": log.tool_success,
            "structured_valid": log.structured_valid,
            "provider": log.provider,
            "latency_ms": log.latency_ms,
            "created_at": log.created_at,
        }
        for log in logs
    ]
