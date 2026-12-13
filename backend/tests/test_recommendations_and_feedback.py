"""Tests for personalized recommendations, feedback-driven ranking, and application tracking."""

from fastapi.testclient import TestClient

from backend.tests.conftest import register_and_login


def test_recommendations_explainability_and_feedback_loop(client: TestClient):
    headers = register_and_login(client, "recs@example.com", "Rec Tester")

    # Configure skills & preferences
    client.put(
        "/api/v1/profiles/me",
        headers=headers,
        json={
            "years_of_experience": 0,
            "skills": [
                {"skill_name": "Python", "proficiency": "advanced"},
                {"skill_name": "FastAPI", "proficiency": "intermediate"},
                {"skill_name": "LangGraph", "proficiency": "intermediate"},
                {"skill_name": "pgvector", "proficiency": "intermediate"},
            ],
        },
    )
    client.put(
        "/api/v1/preferences/me",
        headers=headers,
        json={
            "preferred_roles": ["AI Software Engineer Intern"],
            "preferred_locations": ["San Francisco"],
            "remote_preference": "hybrid",
            "experience_level": "internship",
            "min_salary": 90000,
        },
    )

    rec_resp = client.get("/api/v1/recommendations?top_k=5", headers=headers)
    assert rec_resp.status_code == 200
    rec_data = rec_resp.json()
    assert rec_data["total"] == 5
    top_job = rec_data["recommendations"][0]
    assert 0.0 <= top_job["recommendation_score"] <= 1.0
    assert "not a hiring probability" in top_job["explanation"].lower()
    assert isinstance(top_job["matched_skills"], list)
    assert isinstance(top_job["missing_skills"], list)
    assert "semantic_relevance" in top_job["score_breakdown"]

    # Save top job & track application status
    second_job = rec_data["recommendations"][1]
    save_resp = client.post(
        "/api/v1/feedback/saved-jobs",
        headers=headers,
        json={"job_id": top_job["job_id"], "application_status": "saved", "notes": "Top target role"},
    )
    assert save_resp.status_code == 201
    saved_id = save_resp.json()["id"]

    patch_resp = client.patch(
        f"/api/v1/feedback/saved-jobs/{saved_id}",
        headers=headers,
        json={"application_status": "applied", "notes": "Submitted portfolio + GitHub"},
    )
    assert patch_resp.status_code == 200
    assert patch_resp.json()["application_status"] == "applied"

    # Dismiss second_job and ensure it is excluded from subsequent recommendations
    dismiss_resp = client.post(
        "/api/v1/feedback",
        headers=headers,
        json={"job_id": second_job["job_id"], "feedback_type": "dismissed", "reason": "Not interested"},
    )
    assert dismiss_resp.status_code == 201

    rec_after = client.get("/api/v1/recommendations?top_k=10", headers=headers)
    assert rec_after.status_code == 200
    returned_ids = {r["job_id"] for r in rec_after.json()["recommendations"]}
    assert second_job["job_id"] not in returned_ids

    # User isolation: another user cannot modify or delete this saved job
    other_headers = register_and_login(client, "intruder@example.com", "Other User")
    bad_patch = client.patch(
        f"/api/v1/feedback/saved-jobs/{saved_id}",
        headers=other_headers,
        json={"application_status": "rejected"},
    )
    assert bad_patch.status_code == 404


def test_feedback_improves_ndcg_on_fixed_dataset(db_session):
    from backend.app.evaluation.retrieval_eval import ndcg_at_k
    from backend.app.models.job import Job
    from backend.app.recommendations.personalization import record_feedback
    from backend.app.recommendations.ranking import generate_personalized_recommendations
    from backend.app.schemas.auth import UserRegisterRequest
    from backend.app.services.user_service import register_user

    user = register_user(
        db_session,
        UserRegisterRequest(email="fb_ndcg@example.com", full_name="Feedback Eval", password="Password123!"),
    )
    # Target set: ML/Recommendation/NLP roles
    relevant_exts = {"SYN-003", "SYN-007", "SYN-011", "SYN-024"}
    target_jobs = db_session.query(Job).filter(Job.external_id.in_(list(relevant_exts))).all()

    before = generate_personalized_recommendations(db_session, user.id, top_k=10, persist_history=False)
    before_exts = [r.external_id for r in before if r.external_id]
    ndcg_before = ndcg_at_k(before_exts, relevant_exts, 5)

    # Record positive feedback on two relevant jobs and negative on non-relevant top job
    for tj in target_jobs[:2]:
        record_feedback(db_session, user.id, tj.id, "positive", reason="Strong fit")
    for r in before[:3]:
        if r.external_id not in relevant_exts:
            record_feedback(db_session, user.id, r.job_id, "negative", reason="Not relevant")

    after = generate_personalized_recommendations(db_session, user.id, top_k=10, persist_history=False)
    after_exts = [r.external_id for r in after if r.external_id]
    ndcg_after = ndcg_at_k(after_exts, relevant_exts, 5)

    assert ndcg_after >= ndcg_before
    assert ndcg_after > 0.0

