"""Tests for LangGraph AI Career Agent, tool execution, memory persistence, isolation, and RAG grounding."""

from fastapi.testclient import TestClient

from backend.app.agents.tools import execute_save_job_tool, execute_search_jobs_tool
from backend.app.rag.generator import generate_grounded_rag_answer
from backend.tests.conftest import register_and_login


def test_agent_workflow_memory_persistence_and_user_isolation(client: TestClient):
    headers_a = register_and_login(client, "agent_a@example.com", "Agent User A")
    headers_b = register_and_login(client, "agent_b@example.com", "Agent User B")

    # Turn 1: User A states skills, role, and location -> agent extracts, persists memory, searches jobs
    turn1 = client.post(
        "/api/v1/agent/chat",
        headers=headers_a,
        json={
            "message": "I know Python, FastAPI, and pgvector. Find me AI Software Engineer internships in San Francisco."
        },
    )
    assert turn1.status_code == 200
    t1 = turn1.json()
    conv_id = t1["conversation_id"]
    tool_names = [t["tool_name"] for t in t1["tools_invoked"]]
    assert "get_candidate_memory" in tool_names
    assert "update_preferences_memory" in tool_names
    assert "search_jobs" in tool_names
    assert t1["structured_output"]["grounded"] is True
    assert len(t1["structured_output"]["citations"]) > 0

    # Verify persistent memory saved for User A
    mem_a = client.get("/api/v1/memory", headers=headers_a)
    assert mem_a.status_code == 200
    mem_keys_a = {m["memory_key"] for m in mem_a.json()}
    assert "python" in mem_keys_a
    assert "san francisco" in mem_keys_a

    # Verify User B has ZERO access to User A's memories or conversation
    mem_b = client.get("/api/v1/memory", headers=headers_b)
    assert mem_b.status_code == 200
    assert mem_b.json() == []

    conv_b = client.get(f"/api/v1/agent/conversations/{conv_id}", headers=headers_b)
    assert conv_b.status_code == 404

    # Turn 2: Follow-up in same conversation recalling preferences & saving SYN-001
    turn2 = client.post(
        "/api/v1/agent/chat",
        headers=headers_a,
        json={"message": "What do you remember about my preferences?", "conversation_id": conv_id},
    )
    assert turn2.status_code == 200
    assert "Python" in turn2.json()["reply"] or "python" in turn2.json()["reply"].lower()

    turn3 = client.post(
        "/api/v1/agent/chat",
        headers=headers_a,
        json={"message": "Please save job SYN-001 to my list.", "conversation_id": conv_id},
    )
    assert turn3.status_code == 200
    assert any(t["tool_name"] == "save_job" and t["success"] for t in turn3.json()["tools_invoked"])

    # Turn 4: Delete a memory item via agent
    turn4 = client.post(
        "/api/v1/agent/chat",
        headers=headers_a,
        json={"message": "Please forget my location memory for San Francisco."},
    )
    assert turn4.status_code == 200
    mem_a_after = client.get("/api/v1/memory", headers=headers_a).json()
    assert "san francisco" not in {m["memory_key"] for m in mem_a_after}


def test_rag_insufficient_context_and_tool_validation(db_session):
    # Empty retrieval context must refuse fabrication
    rag_empty = generate_grounded_rag_answer("lunar mining pilot job", contexts=[])
    assert rag_empty["insufficient_context"] is True
    assert rag_empty["citations"] == []
    assert rag_empty["grounded"] is True

    # Invalid tool arguments must fail gracefully without crashing
    bad_search = execute_search_jobs_tool(db_session, {"query": ""})
    assert bad_search.success is False
    assert "Invalid tool arguments" in bad_search.summary

    bad_save = execute_save_job_tool(db_session, user_id=None, raw_args={"job_ref": ""})  # type: ignore[arg-type]
    assert bad_save.success is False
