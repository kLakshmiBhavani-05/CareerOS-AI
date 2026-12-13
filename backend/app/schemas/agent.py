"""AI Career Agent, Conversation, Memory, and RAG Pydantic schemas."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, ConfigDict, Field


class AgentChatRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=4000)
    conversation_id: Optional[uuid.UUID] = None
    top_k: int = Field(default=5, ge=1, le=20)


class StructuredAgentOutput(BaseModel):
    intent: str
    summary: str
    extracted_preferences: Dict[str, Any] = Field(default_factory=dict)
    recommended_job_ids: List[str] = Field(default_factory=list)
    citations: List[Dict[str, Any]] = Field(default_factory=list)
    missing_skills_analysis: List[str] = Field(default_factory=list)
    next_steps: List[str] = Field(default_factory=list)
    grounded: bool = True
    insufficient_context: bool = False


class AgentToolCallRecord(BaseModel):
    tool_name: str
    arguments: Dict[str, Any]
    success: bool
    result_summary: str


class AgentChatResponse(BaseModel):
    conversation_id: uuid.UUID
    message_id: uuid.UUID
    reply: str
    structured_output: StructuredAgentOutput
    tools_invoked: List[AgentToolCallRecord]
    provider: str
    latency_ms: int


class ConversationMessageResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    role: str
    content: str
    structured_payload: Optional[Dict[str, Any]] = None
    tool_calls: Optional[List[Dict[str, Any]]] = None
    created_at: datetime


class ConversationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    title: str
    created_at: datetime
    updated_at: datetime
    messages: List[ConversationMessageResponse] = Field(default_factory=list)


class MemoryUpsertRequest(BaseModel):
    memory_type: str = Field(..., pattern="^(skill|role|location|salary|goal|note)$")
    memory_key: str = Field(..., min_length=1, max_length=120)
    memory_value: str = Field(..., min_length=1, max_length=2000)
    confidence: float = Field(default=1.0, ge=0.0, le=1.0)


class MemoryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    memory_type: str
    memory_key: str
    memory_value: str
    confidence: float
    source: str
    is_active: bool
    updated_at: datetime
