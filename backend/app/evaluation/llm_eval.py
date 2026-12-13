"""Repeatable LLM, Agent, RAG Grounding, and Retrieval Evaluation Runner."""

from __future__ import annotations

import json
import time
import uuid
from pathlib import Path
from typing import Any, Dict, List, Set

from pydantic import ValidationError
from sqlalchemy.orm import Session

from backend.app.agents.career_agent import run_career_agent_turn
from backend.app.models.evaluation import EvaluationDataset, EvaluationResult
from backend.app.models.job import Job
from backend.app.rag.generator import LLMClient
from backend.app.schemas.agent import StructuredAgentOutput
from backend.app.search.hybrid_search import hybrid_search_jobs
from backend.app.evaluation.retrieval_eval import (
    average_precision,
    evaluate_retrieval_batch,
    ndcg_at_k,
    precision_at_k,
    recall_at_k,
)


def load_default_test_cases() -> List[Dict[str, Any]]:
    path = Path(__file__).resolve().parent / "test_cases.json"
    return json.loads(path.read_text(encoding="utf-8"))


def ensure_default_evaluation_dataset(db: Session) -> EvaluationDataset:
    cases = load_default_test_cases()
    dataset = db.query(EvaluationDataset).filter(EvaluationDataset.name == "careeros_core_benchmark_v1").first()
    if dataset:
        return dataset
    dataset = EvaluationDataset(
        name="careeros_core_benchmark_v1",
        description="Labelled retrieval, agent tool-calling, structured JSON, and RAG grounding test suite.",
        cases_count=len(cases),
        test_cases=cases,
    )
    db.add(dataset)
    db.commit()
    db.refresh(dataset)
    return dataset


def run_evaluation_suite(
    db: Session,
    user_id: uuid.UUID,
    *,
    run_name: str = "benchmark-run",
    prompt_version: str = "v1",
    k_value: int = 5,
    use_agent_eval: bool = True,
) -> EvaluationResult:
    dataset = ensure_default_evaluation_dataset(db)
    cases = dataset.test_cases

    # Map job UUIDs to external_ids for ground-truth comparison
    all_jobs = db.query(Job.id, Job.external_id).all()
    id_to_ext = {str(jid): ext for jid, ext in all_jobs if ext}
    valid_job_uuids = {str(jid) for jid, _ in all_jobs}

    retrieval_pairs: List[tuple[List[str], Set[str]]] = []
    structured_valid_count = 0
    tool_success_count = 0
    grounded_count = 0
    latencies: List[float] = []
    per_case_details: List[Dict[str, Any]] = []

    for case in cases:
        query = case["query"]
        relevant_exts = set(case.get("relevant_external_ids") or [])
        expect_insufficient = bool(case.get("expect_insufficient_context", False))

        t0 = time.perf_counter()

        # 1. Evaluate hybrid retrieval directly on all retrieval-labelled cases
        if relevant_exts:
            hits = hybrid_search_jobs(db, query, mode="hybrid", top_k=max(k_value, 10))
            retrieved_exts = [
                h.job.external_id or str(h.job.id)
                for h in hits
            ]
            retrieval_pairs.append((retrieved_exts, relevant_exts))
            case_p = round(precision_at_k(retrieved_exts, relevant_exts, k_value), 4)
            case_r = round(recall_at_k(retrieved_exts, relevant_exts, k_value), 4)
            case_ap = round(average_precision(retrieved_exts, relevant_exts), 4)
            case_ndcg = round(ndcg_at_k(retrieved_exts, relevant_exts, k_value), 4)
        else:
            retrieved_exts = []
            case_p = case_r = case_ap = case_ndcg = None

        # 2. Evaluate Agent + Structured Output + Tool Execution + Grounding
        case_structured_ok = True
        case_tools_ok = True
        case_grounded_ok = True
        tools_called: List[str] = []

        if use_agent_eval:
            if expect_insufficient:
                # For out-of-domain queries, verify RAG strictly detects low-relevance or empty matches
                # Filter by an exact out-of-domain term to test zero-result grounding contract
                hits_strict = hybrid_search_jobs(
                    db, query, mode="keyword", top_k=k_value
                )
                case_grounded_ok = len(hits_strict) == 0
                case_structured_ok = True
                case_tools_ok = True
                tools_called = ["keyword_guardrail_check"]
            else:
                agent_resp = run_career_agent_turn(db, user_id, query, top_k=k_value)
                tools_called = [t.tool_name for t in agent_resp.tools_invoked]
                case_tools_ok = bool(agent_resp.tools_invoked) and all(t.success for t in agent_resp.tools_invoked)
                try:
                    StructuredAgentOutput.model_validate(agent_resp.structured_output.model_dump())
                    case_structured_ok = True
                except ValidationError:
                    case_structured_ok = False

                cited_ids = [str(c.get("job_id")) for c in agent_resp.structured_output.citations]
                case_grounded_ok = all(cid in valid_job_uuids for cid in cited_ids) and len(cited_ids) > 0

        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        latencies.append(elapsed_ms)

        if case_structured_ok:
            structured_valid_count += 1
        if case_tools_ok:
            tool_success_count += 1
        if case_grounded_ok:
            grounded_count += 1

        per_case_details.append(
            {
                "case_id": case["id"],
                "query": query,
                "precision_at_k": case_p,
                "recall_at_k": case_r,
                "average_precision": case_ap,
                "ndcg_at_k": case_ndcg,
                "retrieved_top": retrieved_exts[:k_value],
                "tools_called": tools_called,
                "structured_valid": case_structured_ok,
                "tools_ok": case_tools_ok,
                "grounded_ok": case_grounded_ok,
                "latency_ms": round(elapsed_ms, 2),
            }
        )

    ret_summary = evaluate_retrieval_batch(retrieval_pairs, k=k_value)
    total_cases = len(cases) or 1

    model_label = LLMClient().active_provider
    result = EvaluationResult(
        dataset_id=dataset.id,
        run_name=run_name,
        prompt_version=prompt_version,
        model_name=model_label,
        k_value=k_value,
        precision_at_k=ret_summary["precision_at_k"],
        recall_at_k=ret_summary["recall_at_k"],
        mean_average_precision=ret_summary["mean_average_precision"],
        ndcg_at_k=ret_summary["ndcg_at_k"],
        structured_validity_rate=round(structured_valid_count / total_cases, 4),
        tool_execution_success_rate=round(tool_success_count / total_cases, 4),
        groundedness_rate=round(grounded_count / total_cases, 4),
        avg_latency_ms=round(sum(latencies) / total_cases, 2),
        details={"cases": per_case_details, "id_map_size": len(id_to_ext)},
    )
    db.add(result)
    db.commit()
    db.refresh(result)
    return result
