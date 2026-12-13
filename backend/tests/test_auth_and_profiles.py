"""Tests for authentication, authorization, candidate profiles, and preferences."""

from fastapi.testclient import TestClient

from backend.tests.conftest import register_and_login


def test_user_registration_login_and_auth_guards(client: TestClient):
    # Unauthenticated access must fail
    assert client.get("/api/v1/auth/me").status_code == 401
    assert client.get("/api/v1/profiles/me").status_code == 401

    headers = register_and_login(client, "alice@example.com", "Alice Candidate")

    me = client.get("/api/v1/auth/me", headers=headers)
    assert me.status_code == 200
    assert me.json()["email"] == "alice@example.com"

    # Duplicate email returns 409
    dup = client.post(
        "/api/v1/auth/register",
        json={"email": "alice@example.com", "full_name": "Alice Two", "password": "Password123!"},
    )
    assert dup.status_code == 409

    # Wrong password returns 401
    bad_login = client.post(
        "/api/v1/auth/login",
        json={"email": "alice@example.com", "password": "WrongPassword"},
    )
    assert bad_login.status_code == 401


def test_profile_and_preferences_crud(client: TestClient):
    headers = register_and_login(client, "bob@example.com", "Bob Graduate")

    prof_update = client.put(
        "/api/v1/profiles/me",
        headers=headers,
        json={
            "headline": "CS New Grad | Backend & AI Systems",
            "education": "B.S. Computer Science",
            "graduation_year": 2026,
            "years_of_experience": 1,
            "current_location": "San Francisco, CA",
            "resume_summary": "Built FastAPI services, LangGraph agents, and pgvector RAG systems.",
            "skills": [
                {"skill_name": "Python", "proficiency": "advanced", "years_used": 3},
                {"skill_name": "FastAPI", "proficiency": "intermediate", "years_used": 1},
                {"skill_name": "PostgreSQL", "proficiency": "intermediate", "years_used": 1},
            ],
        },
    )
    assert prof_update.status_code == 200
    data = prof_update.json()
    assert data["headline"] == "CS New Grad | Backend & AI Systems"
    assert len(data["skills"]) == 3
    assert {s["skill_name_normalized"] for s in data["skills"]} == {"python", "fastapi", "postgresql"}

    pref_update = client.put(
        "/api/v1/preferences/me",
        headers=headers,
        json={
            "preferred_roles": ["AI Software Engineer Intern", "Backend Engineer"],
            "preferred_locations": ["San Francisco", "Remote"],
            "remote_preference": "hybrid",
            "experience_level": "entry_level",
            "min_salary": 100000,
            "career_goals": "Join an early-stage AI startup building production RAG and agent systems.",
        },
    )
    assert pref_update.status_code == 200
    pdata = pref_update.json()
    assert pdata["min_salary"] == 100000
    assert "Backend Engineer" in pdata["preferred_roles"]
