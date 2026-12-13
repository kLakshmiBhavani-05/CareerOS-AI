"""High-level Career Agent service managing conversations, execution logs, and LangGraph invocations."""

from __future__ import annotations

import time
import uuid
from typing import List, Optional

from fastapi import HTTPException, status
from sqlalchemy.orm import Session, joinedload

from backend.app.agents.graph import build_career_agent_graph, tool_results_to_records
from backend.app.models.agent import AgentExecutionLog, Conversation, ConversationMessage
from backend.app.schemas.agent import AgentChatResponse


def get_or_create_conversation(
    db: Session,
    user_id: uuid.UUID,
    conversation_id: Optional[uuid.UUID] = None,
    first_message: str = "",
) -> Conversation:
    if conversation_id is not None:
        conv = (
            db.query(Conversation)
            .options(joinedload(Conversation.messages))
            .filter(Conversation.id == conversation_id, Conversation.user_id == user_id)
            .first()
        )
        if not conv:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Conversation not found or access denied.",
            )
        return conv

    title = (first_message.strip()[:60] + "...") if len(first_message.strip()) > 60 else (first_message.strip() or "Career Assistant")
    conv = Conversation(user_id=user_id, title=title)
    db.add(conv)
    db.commit()
    db.refresh(conv)
    return conv


def list_user_conversations(db: Session, user_id: uuid.UUID) -> List[Conversation]:
    return (
        db.query(Conversation)
        .options(joinedload(Conversation.messages))
        .filter(Conversation.user_id == user_id)
        .order_by(Conversation.updated_at.desc())
        .all()
    )


def run_career_agent_turn(
    db: Session,
    user_id: uuid.UUID,
    message: str,
    *,
    conversation_id: Optional[uuid.UUID] = None,
    top_k: int = 5,
) -> AgentChatResponse:
    started = time.perf_counter()
    conv = get_or_create_conversation(db, user_id, conversation_id=conversation_id, first_message=message)

    history = [
        {"role": m.role, "content": m.content}
        for m in (conv.messages or [])[-10:]
    ]

    user_msg = ConversationMessage(
        conversation_id=conv.id,
        role="user",
        content=message,
    )
    db.add(user_msg)
    db.commit()

    graph = build_career_agent_graph(db)
    final_state = graph.invoke(
        {
            "user_id": user_id,
            "user_message": message,
            "conversation_history": history,
            "top_k": top_k,
        }
    )

    latency_ms = int((time.perf_counter() - started) * 1000)
    tool_records = tool_results_to_records(final_state.get("tool_results", []))
    structured_output = final_state["structured_output"]
    reply_text = final_state["reply_text"]
    provider = final_state.get("provider", "mock-deterministic")

    assistant_msg = ConversationMessage(
        conversation_id=conv.id,
        role="assistant",
        content=reply_text,
        structured_payload=structured_output.model_dump(),
        tool_calls=[t.model_dump() for t in tool_records],
    )
    db.add(assistant_msg)

    all_tools_ok = all(t.success for t in tool_records) if tool_records else True
    db.add(
        AgentExecutionLog(
            user_id=user_id,
            conversation_id=conv.id,
            user_query=message,
            intent=structured_output.intent,
            tools_invoked=[t.model_dump() for t in tool_records],
            tool_success=all_tools_ok,
            structured_valid=True,
            provider=provider,
            latency_ms=latency_ms,
        )
    )
    db.commit()
    db.refresh(assistant_msg)

    return AgentChatResponse(
        conversation_id=conv.id,
        message_id=assistant_msg.id,
        reply=reply_text,
        structured_output=structured_output,
        tools_invoked=tool_records,
        provider=provider,
        latency_ms=latency_ms,
    )
