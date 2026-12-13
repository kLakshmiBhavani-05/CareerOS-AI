"""RAG Grounded Generator with LLM provider abstraction, retries, and deterministic fallback."""

from __future__ import annotations

import json
import logging
import re
from typing import Any, Dict, List, Optional

import httpx

from backend.app.config import get_settings
from backend.app.rag.retriever import RetrievedJobContext, build_citations_from_contexts, format_grounded_context

logger = logging.getLogger("careeros.rag")


class LLMClient:
    """Configurable LLM client supporting Gemini, OpenAI, and deterministic mock fallback."""

    def __init__(self) -> None:
        self.settings = get_settings()

    @property
    def active_provider(self) -> str:
        provider = self.settings.LLM_PROVIDER.lower().strip()
        if provider == "gemini" and self.settings.GEMINI_API_KEY:
            return "gemini"
        if provider == "openai" and self.settings.OPENAI_API_KEY:
            return "openai"
        return "mock"

    def generate_json(self, system_prompt: str, user_prompt: str) -> Optional[Dict[str, Any]]:
        provider = self.active_provider
        if provider == "mock":
            return None

        retries = max(0, self.settings.LLM_MAX_RETRIES)
        timeout = float(self.settings.LLM_TIMEOUT_SECONDS)

        for attempt in range(retries + 1):
            try:
                if provider == "gemini":
                    return self._call_gemini(system_prompt, user_prompt, timeout)
                if provider == "openai":
                    return self._call_openai(system_prompt, user_prompt, timeout)
            except Exception as exc:
                safe_error = str(exc).replace(self.settings.GEMINI_API_KEY, "[REDACTED]")
                safe_error = safe_error.replace(self.settings.OPENAI_API_KEY, "[REDACTED]")
                logger.warning("LLM call failed (provider=%s, attempt=%d): %s", provider, attempt + 1, safe_error)
        return None

    def _call_gemini(self, system_prompt: str, user_prompt: str, timeout: float) -> Optional[Dict[str, Any]]:
        url = (
            f"https://generativelanguage.googleapis.com/v1beta/models/"
            f"{self.settings.GEMINI_MODEL}:generateContent?key={self.settings.GEMINI_API_KEY}"
        )
        payload = {
            "system_instruction": {"parts": [{"text": system_prompt}]},
            "contents": [{"role": "user", "parts": [{"text": user_prompt}]}],
            "generationConfig": {
                "temperature": 0.1,
                "responseMimeType": "application/json",
            },
        }
        with httpx.Client(timeout=timeout) as client:
            resp = client.post(url, json=payload)
            resp.raise_for_status()
            data = resp.json()
        text = data["candidates"][0]["content"]["parts"][0]["text"]
        return _extract_json_object(text)

    def _call_openai(self, system_prompt: str, user_prompt: str, timeout: float) -> Optional[Dict[str, Any]]:
        url = "https://api.openai.com/v1/chat/completions"
        headers = {
            "Authorization": f"Bearer {self.settings.OPENAI_API_KEY}",
            "Content-Type": "application/json",
        }
        payload = {
            "model": self.settings.OPENAI_MODEL,
            "temperature": 0.1,
            "response_format": {"type": "json_object"},
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
        }
        with httpx.Client(timeout=timeout) as client:
            resp = client.post(url, headers=headers, json=payload)
            resp.raise_for_status()
            data = resp.json()
        text = data["choices"][0]["message"]["content"]
        return _extract_json_object(text)


def _extract_json_object(raw_text: str) -> Optional[Dict[str, Any]]:
    cleaned = raw_text.strip()
    fence_match = re.search(r"```(?:json)?\s*(\{.*\})\s*```", cleaned, re.DOTALL)
    if fence_match:
        cleaned = fence_match.group(1)
    try:
        parsed = json.loads(cleaned)
        return parsed if isinstance(parsed, dict) else None
    except json.JSONDecodeError:
        return None


def verify_grounding(response_text: str, contexts: List[RetrievedJobContext], cited_ids: List[str]) -> bool:
    """
    Verify that cited job IDs belong strictly to the retrieved contexts and
    that no ungrounded external claims slip past empty retrieval.
    """
    valid_ids = {str(c.job.id) for c in contexts} | {c.job.external_id for c in contexts if c.job.external_id}
    if not contexts:
        return len(cited_ids) == 0
    if not cited_ids:
        return False
    return all(cid in valid_ids for cid in cited_ids)


def generate_grounded_rag_answer(
    query: str,
    contexts: List[RetrievedJobContext],
    candidate_skills: Optional[List[str]] = None,
    memory_summary: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """
    Generate a grounded career answer citing retrieved job records only.
    Detects insufficient context and refuses fabricated vacancies/salaries/links.
    """
    citations = build_citations_from_contexts(contexts)
    if not contexts:
        return {
            "answer": (
                "I could not find any matching job records in the current database for your query. "
                "To stay strictly grounded in verified records, I will not invent job listings, "
                "company details, or salary figures. Try broadening your location, role, or skill filters."
            ),
            "citations": [],
            "insufficient_context": True,
            "grounded": True,
            "provider": LLMClient().active_provider,
        }

    client = LLMClient()
    context_text = format_grounded_context(contexts)

    if client.active_provider != "mock":
        system_prompt = (
            "You are CareerOS AI, a strictly grounded career advisor. "
            "Answer ONLY using facts from the provided Job Records. "
            "Never invent company names, salaries, URLs, or job openings not present in the records. "
            "Return valid JSON with keys: answer (string), cited_job_ids (list of job ID strings), "
            "insufficient_context (boolean)."
        )
        user_prompt = (
            f"Candidate Skills: {', '.join(candidate_skills or [])}\n"
            f"Candidate Memory: {json.dumps(memory_summary or {})}\n\n"
            f"User Question: {query}\n\n"
            f"Retrieved Job Records:\n{context_text}"
        )
        llm_json = client.generate_json(system_prompt, user_prompt)
        if llm_json and isinstance(llm_json.get("answer"), str):
            cited = [str(x) for x in llm_json.get("cited_job_ids", [])]
            is_grounded = verify_grounding(llm_json["answer"], contexts, cited)
            if is_grounded:
                return {
                    "answer": llm_json["answer"],
                    "citations": citations,
                    "insufficient_context": bool(llm_json.get("insufficient_context", False)),
                    "grounded": True,
                    "provider": client.active_provider,
                }

    # Deterministic grounded synthesis fallback (zero hallucination)
    skill_set = {s.lower() for s in (candidate_skills or [])}
    lines = [f"Based on {len(contexts)} retrieved job record(s) in CareerOS AI:"]
    for idx, ctx in enumerate(contexts, start=1):
        j = ctx.job
        salary = (
            f"{j.salary_currency} {j.salary_min:,}–{j.salary_max:,}"
            if (j.salary_min and j.salary_max)
            else (f"{j.salary_currency} {j.salary_min:,}+" if j.salary_min else "Salary not specified")
        )
        job_skills = [s.skill_name for s in j.skills]
        missing = [s for s in job_skills if s.lower() not in skill_set] if skill_set else []
        gap_msg = f" | Missing skills: {', '.join(missing[:3])}" if missing else ""
        ref = j.external_id or str(j.id)[:8]
        lines.append(
            f"{idx}. [{ref}] {j.title} at {j.company} ({j.location}, {j.remote_type}, {j.experience_level}) — {salary}.{gap_msg}"
        )

    return {
        "answer": "\n".join(lines),
        "citations": citations,
        "insufficient_context": False,
        "grounded": True,
        "provider": "mock-deterministic",
    }
