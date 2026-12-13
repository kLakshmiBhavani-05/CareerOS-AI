"""Tests for retrieval metrics, LLM evaluation suite, and system endpoints."""

from fastapi.testclient import TestClient

from backend.app.evaluation.retrieval_eval import average_precision, ndcg_at_k, precision_at_k, recall_at_k
from backend.tests.conftest import register_and_login


def test_retrieval_metric_calculations():
    retrieved = ["J1", "J2", "J3", "J4", "J5"]
    relevant = {"J1", "J3", "J6"}
    assert round(precision_at_k(retrieved, relevant, 5), 4) == 0.4
    assert round(recall_at_k(retrieved, relevant, 5), 4) == 0.6667
    # AP = (1/1 + 2/3) / 3 = 0.5556
    assert round(average_precision(retrieved, relevant), 4) == 0.5556
    assert 0.0 < ndcg_at_k(retrieved, relevant, 5) <= 1.0


def test_evaluation_pipeline_and_health_endpoint(client: TestClient):
    health = client.get("/health")
    assert health.status_code == 200
    hdata = health.json()
    assert hdata["status"] == "healthy"
    assert hdata["database_connected"] is True
    assert hdata["active_jobs"] >= 30

    headers = register_and_login(client, "evaluator@example.com", "Eval Runner")

    run_resp = client.post(
        "/api/v1/evaluation/run",
        headers=headers,
        json={"run_name": "pytest-eval-run", "prompt_version": "v1", "k_value": 5, "use_agent_eval": True},
    )
    assert run_resp.status_code == 200
    edata = run_resp.json()
    assert edata["run_name"] == "pytest-eval-run"
    assert edata["precision_at_k"] > 0.0
    assert edata["recall_at_k"] > 0.0
    assert edata["ndcg_at_k"] > 0.0
    assert edata["structured_validity_rate"] == 1.0
    assert edata["tool_execution_success_rate"] == 1.0
    assert edata["groundedness_rate"] == 1.0

    results_list = client.get("/api/v1/evaluation/results")
    assert results_list.status_code == 200
    assert len(results_list.json()) >= 1
