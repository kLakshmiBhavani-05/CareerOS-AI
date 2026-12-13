"""Validated backend tools executed by the LangGraph AI Career Agent."""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field, ValidationError
from sqlalchemy.orm import Session

from backend.app.agents.memory import (
    build_memory_context_summary,
    delete_memory_by_key,
    sync_extracted_preferences_to_memory,
)
from backend.app.models.interaction import JobFeedback, SavedJob
from backend.app.models.job import Job
from backend.app.rag.retriever import RetrievedJobContext, retrieve_job_context
from backend.app.recommendations.ranking import generate_personalized_recommendations


class SearchJobsToolArgs(BaseModel):
    query: str = Field(..., min_length=1, max_length=500)
    location: Optional[str] = None
    remote_type: Optional[str] = Field(default=None, pattern="^(remote|hybrid|onsite)$")
    experience_level: Optional[str] = Field(default=None, pattern="^(internship|entry_level|mid_level|senior)$")
    min_salary: Optional[int] = Field(default=None, ge=0)
    top_k: int = Field(default=5, ge=1, le=20)


class RecommendJobsToolArgs(BaseModel):
    query_context: Optional[str] = None
    top_k: int = Field(default=5, ge=1, le=20)


class SaveJobToolArgs(BaseModel):
    job_ref: str = Field(..., min_length=1)
    notes: Optional[str] = None


class UpdatePreferencesToolArgs(BaseModel):
    skills: List[str] = Field(default_factory=list)
    roles: List[str] = Field(default_factory=list)
    locations: List[str] = Field(default_factory=list)
    remote_type: Optional[str] = None
    experience_level: Optional[str] = None
    min_salary: Optional[int] = None


class DeleteMemoryToolArgs(BaseModel):
    memory_key: str = Field(..., min_length=1)


@dataclass
class ToolExecutionResult:
    tool_name: str
    arguments: Dict[str, Any]
    success: bool
    summary: str
    data: Any = None


def execute_search_jobs_tool(db: Session, raw_args: Dict[str, Any]) -> ToolExecutionResult:
    try:
        args = SearchJobsToolArgs(**raw_args)
    except ValidationError as exc:
        return ToolExecutionResult(
            tool_name="search_jobs",
            arguments=raw_args,
            success=False,
            summary=f"Invalid tool arguments: {exc.errors()}",
            data=[],
        )

    try:
        contexts: List[RetrievedJobContext] = retrieve_job_context(
            db,
            args.query,
            location=args.location,
            remote_type=args.remote_type,
            experience_level=args.experience_level,
            min_salary=args.min_salary,
            top_k=args.top_k,
        )
        return ToolExecutionResult(
            tool_name="search_jobs",
            arguments=args.model_dump(),
            success=True,
            summary=f"Retrieved {len(contexts)} matching job record(s).",
            data=contexts,
        )
    except Exception as exc:
        return ToolExecutionResult(
            tool_name="search_jobs",
            arguments=args.model_dump(),
            success=False,
            summary=f"Search execution failed: {exc}",
            data=[],
        )


def execute_recommend_jobs_tool(
    db: Session, user_id: uuid.UUID, raw_args: Dict[str, Any]
) -> ToolExecutionResult:
    try:
        args = RecommendJobsToolArgs(**raw_args)
    except ValidationError as exc:
        return ToolExecutionResult(
            tool_name="get_personalized_recommendations",
            arguments=raw_args,
            success=False,
            summary=f"Invalid recommendation arguments: {exc.errors()}",
            data=[],
        )

    try:
        recs = generate_personalized_recommendations(
            db,
            user_id,
            query_context=args.query_context,
            top_k=args.top_k,
            persist_history=True,
        )
        return ToolExecutionResult(
            tool_name="get_personalized_recommendations",
            arguments=args.model_dump(),
            success=True,
            summary=f"Generated {len(recs)} personalized recommendation(s).",
            data=recs,
        )
    except Exception as exc:
        return ToolExecutionResult(
            tool_name="get_personalized_recommendations",
            arguments=args.model_dump(),
            success=False,
            summary=f"Recommendation engine failed: {exc}",
            data=[],
        )


def execute_save_job_tool(
    db: Session, user_id: uuid.UUID, raw_args: Dict[str, Any]
) -> ToolExecutionResult:
    try:
        args = SaveJobToolArgs(**raw_args)
    except ValidationError as exc:
        return ToolExecutionResult(
            tool_name="save_job",
            arguments=raw_args,
            success=False,
            summary=f"Invalid save_job arguments: {exc.errors()}",
            data=None,
        )

    ref = args.job_ref.strip()
    job: Optional[Job] = None
    try:
        parsed_uuid = uuid.UUID(ref)
        job = db.query(Job).filter(Job.id == parsed_uuid).first()
    except ValueError:
        job = db.query(Job).filter(Job.external_id.ilike(ref)).first()

    if not job:
        return ToolExecutionResult(
            tool_name="save_job",
            arguments=args.model_dump(),
            success=False,
            summary=f"Job reference '{ref}' not found in database.",
            data=None,
        )

    existing = (
        db.query(SavedJob)
        .filter(SavedJob.user_id == user_id, SavedJob.job_id == job.id)
        .first()
    )
    if existing:
        return ToolExecutionResult(
            tool_name="save_job",
            arguments=args.model_dump(),
            success=True,
            summary=f"Job '{job.title}' ({job.external_id or job.id}) is already in your saved jobs.",
            data={"job_id": str(job.id), "title": job.title},
        )

    db.add(SavedJob(user_id=user_id, job_id=job.id, application_status="saved", notes=args.notes))
    db.add(JobFeedback(user_id=user_id, job_id=job.id, feedback_type="saved", signal_weight=0.8, reason="Saved via AI Agent"))
    db.commit()
    return ToolExecutionResult(
        tool_name="save_job",
        arguments=args.model_dump(),
        success=True,
        summary=f"Saved '{job.title}' at {job.company} to your saved opportunities.",
        data={"job_id": str(job.id), "title": job.title, "company": job.company},
    )


def execute_update_preferences_tool(
    db: Session, user_id: uuid.UUID, raw_args: Dict[str, Any]
) -> ToolExecutionResult:
    try:
        args = UpdatePreferencesToolArgs(**raw_args)
    except ValidationError as exc:
        return ToolExecutionResult(
            tool_name="update_preferences_memory",
            arguments=raw_args,
            success=False,
            summary=f"Invalid preference arguments: {exc.errors()}",
            data=[],
        )

    saved = sync_extracted_preferences_to_memory(db, user_id, args.model_dump())
    return ToolExecutionResult(
        tool_name="update_preferences_memory",
        arguments=args.model_dump(),
        success=True,
        summary=f"Updated {len(saved)} structured memory/preference item(s).",
        data=[{"type": m.memory_type, "key": m.memory_key, "value": m.memory_value} for m in saved],
    )


def execute_get_memory_tool(db: Session, user_id: uuid.UUID) -> ToolExecutionResult:
    summary = build_memory_context_summary(db, user_id)
    return ToolExecutionResult(
        tool_name="get_candidate_memory",
        arguments={},
        success=True,
        summary=f"Loaded structured candidate memory ({summary['memory_count']} explicit memory entries).",
        data=summary,
    )


def execute_delete_memory_tool(
    db: Session, user_id: uuid.UUID, raw_args: Dict[str, Any]
) -> ToolExecutionResult:
    try:
        args = DeleteMemoryToolArgs(**raw_args)
    except ValidationError as exc:
        return ToolExecutionResult(
            tool_name="delete_memory",
            arguments=raw_args,
            success=False,
            summary=f"Invalid delete_memory arguments: {exc.errors()}",
            data=False,
        )

    deleted_any = False
    for mem_type in ("skill", "role", "location", "salary", "goal", "note"):
        if delete_memory_by_key(db, user_id, mem_type, args.memory_key):
            deleted_any = True
    return ToolExecutionResult(
        tool_name="delete_memory",
        arguments=args.model_dump(),
        success=deleted_any,
        summary=(
            f"Deleted memory '{args.memory_key}'."
            if deleted_any
            else f"No active memory matched key '{args.memory_key}'."
        ),
        data=deleted_any,
    )
