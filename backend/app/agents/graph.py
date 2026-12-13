"""LangGraph stateful workflow orchestrating memory, intent parsing, tool calling, and RAG synthesis."""

from __future__ import annotations

import json
import re
import uuid
import time
import logging
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FuturesTimeoutError
from typing import Any, Dict, List, Optional, TypedDict

from langgraph.graph import END, START, StateGraph
from sqlalchemy.orm import Session

from backend.app.agents.prompts import INTENT_AND_EXTRACTION_SYSTEM_PROMPT, SYNTHESIS_SYSTEM_PROMPT
from backend.app.agents.tools import (
    ToolExecutionResult,
    execute_delete_memory_tool,
    execute_get_memory_tool,
    execute_recommend_jobs_tool,
    execute_save_job_tool,
    execute_search_jobs_tool,
    execute_update_preferences_tool,
)
from backend.app.models.job import Job
from backend.app.rag.generator import LLMClient, generate_grounded_rag_answer
from backend.app.rag.retriever import RetrievedJobContext, build_citations_from_contexts
from backend.app.schemas.agent import AgentToolCallRecord, StructuredAgentOutput
from backend.app.schemas.job import RecommendationItem
from backend.app.utils.text import KNOWN_TECH_SKILLS, SKILL_ALIASES
from backend.app.config import get_settings


def execute_with_timeout(func, *args, timeout_seconds: Optional[float] = None, **kwargs):
    """Execute a graph tool with a bounded wall-clock timeout."""
    timeout_seconds = timeout_seconds or float(get_settings().LLM_TIMEOUT_SECONDS)
    with ThreadPoolExecutor(max_workers=1) as executor:
        future = executor.submit(func, *args, **kwargs)
        try:
            return future.result(timeout=timeout_seconds)
        except FuturesTimeoutError:
            raise TimeoutError(f"Tool exceeded {timeout_seconds:.1f}s timeout")


class CareerAgentState(TypedDict, total=False):
    user_id: uuid.UUID
    user_message: str
    conversation_history: List[Dict[str, str]]
    top_k: int
    memory_summary: Dict[str, Any]
    extracted: Dict[str, Any]
    intent: str
    tool_results: List[ToolExecutionResult]
    retrieved_contexts: List[RetrievedJobContext]
    recommendations: List[RecommendationItem]
    structured_output: StructuredAgentOutput
    reply_text: str
    provider: str
    graph_trace: List[Dict[str, Any]]
    tool_loop_count: int


logger = logging.getLogger("careeros.agent.graph")


def _deterministic_extract_intent_and_prefs(message: str, memory_summary: Dict[str, Any]) -> Dict[str, Any]:
    """Rule + taxonomy parser used when LLM_PROVIDER=mock or as resilient fallback."""
    msg = message.strip()
    lower = msg.lower()

    # Detect intent
    intent = "job_search"
    if re.search(r"\b(forget|delete|remove)\b.*\b(memory|preference|location|skill|role|salary)\b", lower):
        intent = "memory_delete"
    elif re.search(r"\b(what do you remember|my memory|my preferences|what are my skills|recall)\b", lower):
        intent = "memory_recall"
    elif re.search(r"\bsave\b.*(syn-\d+|job|[0-9a-f]{8}-[0-9a-f]{4})", lower):
        intent = "save_job"
    elif re.search(r"\b(recommend|best match|for me|tailored|personalized|match my profile)\b", lower):
        intent = "recommendations"
    elif re.search(r"\b(remember|prefer|update my|i want|my target|my salary|looking for)\b", lower) and not re.search(
        r"\b(find|search|show|list|discover|recommend)\b", lower
    ):
        intent = "update_preferences"

    # Extract skills
    found_skills: List[str] = []
    padded = f" {lower} "
    for sk in KNOWN_TECH_SKILLS:
        if re.search(r"(?<![a-z0-9])" + re.escape(sk) + r"(?![a-z0-9])", padded):
            found_skills.append(sk.upper() if len(sk) <= 3 else sk.title())
    for alias, canon in SKILL_ALIASES.items():
        if re.search(r"(?<![a-z0-9])" + re.escape(alias) + r"(?![a-z0-9])", padded):
            val = canon.upper() if len(canon) <= 3 else canon.title()
            if val not in found_skills:
                found_skills.append(val)

    # Extract roles
    role_patterns = [
        "ai engineer", "ai software engineer", "backend engineer", "backend developer",
        "machine learning engineer", "ml engineer", "full-stack", "fullstack",
        "frontend developer", "data engineer", "data scientist", "nlp engineer",
        "devops", "mlops", "software engineer", "rag engineer",
    ]
    found_roles = [r.title() for r in role_patterns if r in lower]

    # Extract locations
    known_locs = [
        "san francisco", "new york", "seattle", "austin", "boston", "chicago",
        "london", "toronto", "bengaluru", "denver", "san jose", "remote",
    ]
    found_locs = [loc.title() for loc in known_locs if loc in lower]

    remote_type = None
    if "remote" in lower:
        remote_type = "remote"
    elif "hybrid" in lower:
        remote_type = "hybrid"
    elif "onsite" in lower or "on-site" in lower:
        remote_type = "onsite"

    exp_level = None
    if any(w in lower for w in ("intern", "internship", "summer")):
        exp_level = "internship"
    elif any(w in lower for w in ("new grad", "entry", "junior", "graduate", "early career", "early-career")):
        exp_level = "entry_level"
    elif "mid-level" in lower or "mid level" in lower:
        exp_level = "mid_level"
    elif "senior" in lower:
        exp_level = "senior"

    min_salary = None
    sal_match = re.search(r"\$?\s*(\d{2,3})\s*k\b|\$?\s*(\d{5,6})\b", lower)
    if sal_match:
        if sal_match.group(1):
            min_salary = int(sal_match.group(1)) * 1000
        elif sal_match.group(2):
            min_salary = int(sal_match.group(2))

    ref_match = re.search(r"(SYN-\d+|[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12})", msg, re.IGNORECASE)
    target_job_ref = ref_match.group(1).upper() if ref_match else None

    delete_key = None
    if intent == "memory_delete":
        for loc in found_locs:
            delete_key = loc.lower()
            break
        if not delete_key and found_skills:
            delete_key = found_skills[0].lower()
        if not delete_key:
            tail = msg.split()[-1].strip(".,!?").lower()
            delete_key = tail

    # Augment follow-up queries with persistent memory when query is short
    search_query = msg
    if len(msg.split()) <= 5 and memory_summary.get("skills"):
        search_query = f"{msg} {' '.join(memory_summary['skills'][:5])}"

    return {
        "intent": intent,
        "search_query": search_query,
        "roles": found_roles,
        "skills": found_skills,
        "locations": found_locs,
        "remote_type": remote_type,
        "experience_level": exp_level,
        "min_salary": min_salary,
        "target_job_ref": target_job_ref,
        "delete_memory_key": delete_key,
    }


def build_career_agent_graph(db: Session):
    """Compile a LangGraph StateGraph bound to the current request DB session."""

    def load_memory_node(state: CareerAgentState) -> Dict[str, Any]:
        started = time.perf_counter()
        res = execute_get_memory_tool(db, state["user_id"])
        trace = list(state.get("graph_trace", []))
        trace.append({"node": "load_memory", "latency_ms": round((time.perf_counter() - started) * 1000, 2)})
        return {
            "memory_summary": res.data or {},
            "tool_results": [res],
            "graph_trace": trace,
        }

    def extract_intent_node(state: CareerAgentState) -> Dict[str, Any]:
        started = time.perf_counter()
        client = LLMClient()
        mem_summary = state.get("memory_summary", {})
        provider = client.active_provider

        parsed: Optional[Dict[str, Any]] = None
        if provider != "mock":
            history_snippet = state.get("conversation_history", [])[-6:]
            user_prompt = (
                f"Stored Memory: {json.dumps(mem_summary)}\n"
                f"Recent Conversation: {json.dumps(history_snippet)}\n"
                f"Current User Message: {state['user_message']}"
            )
            parsed = client.generate_json(INTENT_AND_EXTRACTION_SYSTEM_PROMPT, user_prompt)

        if not parsed or "intent" not in parsed:
            parsed = _deterministic_extract_intent_and_prefs(state["user_message"], mem_summary)
            provider = "mock-deterministic" if provider == "mock" else f"{provider}+fallback"

        trace = list(state.get("graph_trace", []))
        trace.append({"node": "extract_intent", "intent": str(parsed.get("intent", "job_search")), "provider": provider, "latency_ms": round((time.perf_counter() - started) * 1000, 2)})
        return {
            "extracted": parsed,
            "intent": str(parsed.get("intent", "job_search")),
            "provider": provider,
            "graph_trace": trace,
        }

    def execute_tools_node(state: CareerAgentState) -> Dict[str, Any]:
        started = time.perf_counter()
        user_id = state["user_id"]
        extracted = state.get("extracted", {})
        intent = state.get("intent", "job_search")
        mem_summary = state.get("memory_summary", {})
        top_k = state.get("top_k", 5)

        tool_results = list(state.get("tool_results", []))
        retrieved_contexts: List[RetrievedJobContext] = []
        recommendations: List[RecommendationItem] = []
        loop_count = int(state.get("tool_loop_count", 0))

        # Step 1: If user stated new preferences/skills, persist them automatically
        has_new_prefs = any(
            bool(extracted.get(k))
            for k in ("skills", "roles", "locations", "remote_type", "experience_level", "min_salary")
        )
        if has_new_prefs and intent != "memory_delete":
            try:
                pref_res = execute_with_timeout(
                    execute_update_preferences_tool,
                    db,
                    user_id,
                    {
                        "skills": extracted.get("skills") or [],
                        "roles": extracted.get("roles") or [],
                        "locations": extracted.get("locations") or [],
                        "remote_type": extracted.get("remote_type"),
                        "experience_level": extracted.get("experience_level"),
                        "min_salary": extracted.get("min_salary"),
                    },
                    timeout_seconds=5.0,
                )
            except TimeoutError as exc:
                pref_res = ToolExecutionResult(
                    tool_name="update_preferences_memory",
                    arguments={},
                    success=False,
                    summary=str(exc),
                )
            tool_results.append(pref_res)
            # Refresh memory summary after persistence
            mem_res = execute_get_memory_tool(db, user_id)
            mem_summary = mem_res.data or mem_summary

        # Step 2: Dispatch primary workflow tool(s) by intent
        if intent == "memory_delete" and extracted.get("delete_memory_key"):
            del_res = execute_delete_memory_tool(
                db, user_id, {"memory_key": extracted["delete_memory_key"]}
            )
            tool_results.append(del_res)
            mem_res = execute_get_memory_tool(db, user_id)
            mem_summary = mem_res.data or mem_summary

        elif intent == "save_job" and extracted.get("target_job_ref"):
            save_res = execute_save_job_tool(
                db, user_id, {"job_ref": extracted["target_job_ref"]}
            )
            tool_results.append(save_res)

        elif intent == "recommendations":
            try:
                rec_res = execute_with_timeout(
                    execute_recommend_jobs_tool,
                    db,
                    user_id,
                    {"query_context": state["user_message"], "top_k": top_k},
                    timeout_seconds=5.0,
                )
            except TimeoutError as exc:
                rec_res = ToolExecutionResult(
                    tool_name="get_personalized_recommendations",
                    arguments={},
                    success=False,
                    summary=str(exc),
                )
            tool_results.append(rec_res)
            recommendations = rec_res.data or []
            # Convert recommended jobs into RetrievedJobContext for grounded citation
            if recommendations:
                rec_ids = [r.job_id for r in recommendations]
                jobs_map = {j.id: j for j in db.query(Job).filter(Job.id.in_(rec_ids)).all()}
                for r in recommendations:
                    j_obj = jobs_map.get(r.job_id)
                    if j_obj:
                        retrieved_contexts.append(
                            RetrievedJobContext(
                                job=j_obj,
                                score=r.recommendation_score,
                                citation_id=j_obj.external_id or str(j_obj.id)[:8],
                            )
                        )

        elif intent in ("job_search", "career_qa", "update_preferences"):
            locs = extracted.get("locations") or []
            loc_filter = locs[0] if len(locs) == 1 and locs[0].lower() != "remote" else None
            exp_filter = extracted.get("experience_level") or None
            rem_filter = extracted.get("remote_type") or None
            sal_filter = extracted.get("min_salary") or None

            try:
                search_res = execute_with_timeout(
                    execute_search_jobs_tool,
                    db,
                    {
                        "query": extracted.get("search_query") or state["user_message"],
                        "location": loc_filter,
                        "remote_type": rem_filter,
                        "experience_level": exp_filter,
                        "min_salary": sal_filter,
                        "top_k": top_k,
                    },
                    timeout_seconds=5.0,
                )
            except TimeoutError as exc:
                search_res = ToolExecutionResult(
                    tool_name="search_jobs",
                    arguments={},
                    success=False,
                    summary=str(exc),
                    data=[],
                )
            tool_results.append(search_res)
            retrieved_contexts = search_res.data or []

            # Multi-step enrichment: if filters yielded 0 hits, retry unfiltered semantic search
            if not retrieved_contexts and (loc_filter or exp_filter or rem_filter or sal_filter):
                loop_count += 1
                try:
                    fallback_res = execute_with_timeout(
                        execute_search_jobs_tool,
                        db,
                        {
                            "query": extracted.get("search_query") or state["user_message"],
                            "top_k": top_k,
                        },
                        timeout_seconds=5.0,
                    )
                except TimeoutError as exc:
                    fallback_res = ToolExecutionResult(
                        tool_name="search_jobs",
                        arguments={},
                        success=False,
                        summary=str(exc),
                        data=[],
                    )
                tool_results.append(fallback_res)
                retrieved_contexts = fallback_res.data or []

            # Also compute personalized ranking if user asked for jobs
            if retrieved_contexts:
                try:
                    rec_res = execute_with_timeout(
                        execute_recommend_jobs_tool,
                        db,
                        user_id,
                        {"query_context": state["user_message"], "top_k": min(top_k, 5)},
                        timeout_seconds=5.0,
                    )
                except TimeoutError as exc:
                    rec_res = ToolExecutionResult(
                        tool_name="get_personalized_recommendations",
                        arguments={},
                        success=False,
                        summary=str(exc),
                    )
                tool_results.append(rec_res)
                recommendations = rec_res.data or []

        trace = list(state.get("graph_trace", []))
        trace.append({
            "node": "execute_tools",
            "tool_loop_count": loop_count,
            "tool_names": [r.tool_name for r in tool_results],
            "latency_ms": round((time.perf_counter() - started) * 1000, 2),
        })
        return {
            "memory_summary": mem_summary,
            "tool_results": tool_results,
            "retrieved_contexts": retrieved_contexts,
            "recommendations": recommendations,
            "tool_loop_count": loop_count,
            "graph_trace": trace,
        }

    def synthesize_response_node(state: CareerAgentState) -> Dict[str, Any]:
        started = time.perf_counter()
        intent = state.get("intent", "job_search")
        mem = state.get("memory_summary", {})
        extracted = state.get("extracted", {})
        contexts = state.get("retrieved_contexts", [])
        recommendations = state.get("recommendations", [])
        tool_results = state.get("tool_results", [])

        citations = build_citations_from_contexts(contexts)
        rec_ids = [str(r.job_id) for r in recommendations] or [str(c.job.id) for c in contexts]

        missing_skills: List[str] = []
        for rec in recommendations[:3]:
            for ms in rec.missing_skills:
                if ms not in missing_skills:
                    missing_skills.append(ms)

        insufficient = False
        reply_text = ""
        next_steps: List[str] = []

        if intent == "memory_recall":
            reply_text = (
                f"Here is what I currently remember about your career profile:\n"
                f"- Skills: {', '.join(mem.get('skills', [])) or 'None recorded yet'}\n"
                f"- Preferred Roles: {', '.join(mem.get('preferred_roles', [])) or 'None recorded yet'}\n"
                f"- Locations: {', '.join(mem.get('preferred_locations', [])) or 'Flexible'}\n"
                f"- Remote Preference: {mem.get('remote_preference', 'any')}\n"
                f"- Experience Level: {mem.get('experience_level', 'entry_level')}\n"
                f"- Minimum Salary: {mem.get('min_salary') or 'Not specified'}"
            )
            next_steps = ["Ask me to search jobs matching your remembered profile", "Update or remove any preference anytime"]

        elif intent == "memory_delete":
            del_tool = next((t for t in reversed(tool_results) if t.tool_name == "delete_memory"), None)
            reply_text = del_tool.summary if del_tool else "Processed your memory deletion request."
            next_steps = ["Ask 'What do you remember about me?' to verify your updated preferences"]

        elif intent == "save_job":
            save_tool = next((t for t in reversed(tool_results) if t.tool_name == "save_job"), None)
            reply_text = save_tool.summary if save_tool else "Could not locate the specified job to save."
            next_steps = ["Visit your Saved Jobs or Application Tracker page to add notes or update status"]

        else:
            rag_out = generate_grounded_rag_answer(
                state["user_message"],
                contexts,
                candidate_skills=mem.get("skills", []),
                memory_summary=mem,
            )
            insufficient = bool(rag_out.get("insufficient_context", False))
            reply_text = rag_out["answer"]

            if recommendations and not insufficient:
                top_rec = recommendations[0]
                reply_text += (
                    f"\n\nTop Personalized Match: {top_rec.title} at {top_rec.company} "
                    f"(Alignment Score: {round(top_rec.recommendation_score * 100)}%). "
                    f"{top_rec.explanation}"
                )
            if missing_skills:
                next_steps.append(f"Consider building skills in: {', '.join(missing_skills[:4])}")
            if citations:
                next_steps.append("Save any interesting opportunity or provide positive/negative feedback to refine future rankings.")
            else:
                next_steps.append("Try broadening your search filters or ingesting additional job records.")

        structured = StructuredAgentOutput(
            intent=intent,
            summary=reply_text,
            extracted_preferences={
                k: v for k, v in extracted.items()
                if k in ("roles", "skills", "locations", "remote_type", "experience_level", "min_salary") and v
            },
            recommended_job_ids=rec_ids,
            citations=citations,
            missing_skills_analysis=missing_skills[:6],
            next_steps=next_steps,
            grounded=True,
            insufficient_context=insufficient,
        )

        # Optionally let configured LLM refine summary/next_steps while keeping verified citations intact
        client = LLMClient()
        if client.active_provider != "mock" and contexts and intent not in ("memory_recall", "memory_delete", "save_job"):
            llm_refined = client.generate_json(
                SYNTHESIS_SYSTEM_PROMPT,
                json.dumps(
                    {
                        "user_query": state["user_message"],
                        "draft_summary": reply_text,
                        "citations": citations,
                        "missing_skills": missing_skills[:6],
                    }
                ),
            )
            if llm_refined and isinstance(llm_refined.get("summary"), str):
                structured.summary = llm_refined["summary"]
                reply_text = llm_refined["summary"]
                if isinstance(llm_refined.get("next_steps"), list):
                    structured.next_steps = [str(s) for s in llm_refined["next_steps"][:5]]

        trace = list(state.get("graph_trace", []))
        trace.append({"node": "synthesize_response", "latency_ms": round((time.perf_counter() - started) * 1000, 2)})
        return {
            "structured_output": structured,
            "reply_text": reply_text,
            "graph_trace": trace,
        }

    workflow = StateGraph(CareerAgentState)
    workflow.add_node("load_memory", load_memory_node)
    workflow.add_node("extract_intent", extract_intent_node)
    workflow.add_node("execute_tools", execute_tools_node)
    workflow.add_node("synthesize_response", synthesize_response_node)

    workflow.add_edge(START, "load_memory")
    workflow.add_edge("load_memory", "extract_intent")

    def route_after_intent(state: CareerAgentState) -> str:
        """Deterministic routing guard while preserving the four-stage workflow."""
        intent = str(state.get("intent", "job_search"))
        if intent not in {
            "job_search",
            "career_qa",
            "update_preferences",
            "memory_recall",
            "memory_delete",
            "save_job",
            "recommendations",
        }:
            logger.warning("Unknown agent intent routed safely to job_search: %s", intent)
            state["intent"] = "job_search"
        return "execute_tools"

    workflow.add_conditional_edges(
        "extract_intent",
        route_after_intent,
        {"execute_tools": "execute_tools"},
    )
    workflow.add_edge("execute_tools", "synthesize_response")
    workflow.add_edge("synthesize_response", END)

    return workflow.compile()


def tool_results_to_records(tool_results: List[ToolExecutionResult]) -> List[AgentToolCallRecord]:
    return [
        AgentToolCallRecord(
            tool_name=t.tool_name,
            arguments=t.arguments,
            success=t.success,
            result_summary=t.summary,
        )
        for t in tool_results
    ]
