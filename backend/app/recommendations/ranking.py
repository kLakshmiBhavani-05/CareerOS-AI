"""Explainable personalized recommendation and ranking engine.

Important fairness & transparency guarantees:
- Never uses protected attributes (gender, caste, religion, ethnicity).
- Scores represent preference & skill alignment [0.0, 1.0], NOT probability of getting hired.
"""

from __future__ import annotations

import uuid
from typing import Dict, List, Optional

from sqlalchemy.orm import Session, joinedload

from backend.app.models.interaction import RecommendationHistory
from backend.app.models.job import Job, JobEmbedding
from backend.app.models.user import CandidateProfile, CandidateSkill, CareerPreference
from backend.app.recommendations.personalization import UserFeedbackProfile, build_user_feedback_profile
from backend.app.schemas.job import RecommendationItem
from backend.app.search.embeddings import cosine_similarity, get_embedding_service
from backend.app.utils.text import normalize_skill

DEFAULT_SCORING_WEIGHTS: Dict[str, float] = {
    "semantic_relevance": 0.30,
    "skill_compatibility": 0.30,
    "role_match": 0.15,
    "experience_match": 0.10,
    "location_match": 0.08,
    "salary_match": 0.07,
}

EXPERIENCE_ORDER = {
    "internship": 0,
    "entry_level": 1,
    "mid_level": 2,
    "senior": 3,
}


def _compute_role_score(preferred_roles: List[str], job_title: str) -> float:
    if not preferred_roles:
        return 0.6  # neutral when user has not specified roles
    title_l = job_title.lower()
    best = 0.0
    for role in preferred_roles:
        r_l = role.lower().strip()
        if not r_l:
            continue
        if r_l in title_l:
            return 1.0
        r_tokens = set(r_l.split())
        t_tokens = set(title_l.split())
        overlap = len(r_tokens & t_tokens)
        if r_tokens:
            best = max(best, overlap / len(r_tokens))
    return round(min(1.0, best), 4)


def _compute_experience_score(
    candidate_years: int,
    preferred_level: str,
    job_level: str,
    job_min_years: int,
) -> float:
    pref_rank = EXPERIENCE_ORDER.get(preferred_level, 1)
    job_rank = EXPERIENCE_ORDER.get(job_level, 1)
    level_diff = abs(pref_rank - job_rank)
    if level_diff == 0:
        level_score = 1.0
    elif level_diff == 1:
        level_score = 0.65
    else:
        level_score = 0.25

    if candidate_years >= job_min_years:
        years_score = 1.0
    elif job_min_years - candidate_years == 1:
        years_score = 0.65
    else:
        years_score = 0.25

    return round(0.6 * level_score + 0.4 * years_score, 4)


def _compute_location_score(
    preferred_locations: List[str],
    remote_preference: str,
    job_location: str,
    job_remote_type: str,
) -> float:
    if remote_preference != "any":
        if job_remote_type == remote_preference:
            remote_score = 1.0
        elif remote_preference == "hybrid" and job_remote_type == "remote":
            remote_score = 0.85
        else:
            remote_score = 0.35
    else:
        remote_score = 0.8

    if not preferred_locations:
        return remote_score

    loc_l = job_location.lower()
    if job_remote_type == "remote" and any("remote" in p.lower() for p in preferred_locations):
        return 1.0
    for pref in preferred_locations:
        p = pref.lower().strip()
        if p and (p in loc_l or loc_l in p):
            return 1.0
    if job_remote_type == "remote" and remote_preference in ("any", "remote"):
        return 0.85
    return round(remote_score * 0.6, 4)


def _compute_salary_score(min_salary_pref: Optional[int], job_min: Optional[int], job_max: Optional[int]) -> float:
    if min_salary_pref is None or min_salary_pref <= 0:
        return 0.75
    if job_max is None and job_min is None:
        return 0.5  # unknown salary is neither penalized heavily nor boosted
    effective_top = job_max if job_max is not None else job_min
    assert effective_top is not None
    if effective_top >= min_salary_pref:
        return 1.0
    ratio = effective_top / float(min_salary_pref)
    return round(max(0.1, min(1.0, ratio)), 4)


def _build_explanation(
    job: Job,
    matched_skills: List[str],
    missing_skills: List[str],
    breakdown: Dict[str, float],
    feedback_adj: float,
) -> str:
    reasons: List[str] = []
    if matched_skills:
        reasons.append(f"matches {len(matched_skills)} of your skills ({', '.join(matched_skills[:5])})")
    if breakdown.get("role_match", 0) >= 0.7:
        reasons.append("aligns with your target job roles")
    if breakdown.get("location_match", 0) >= 0.85:
        reasons.append(f"fits your location/remote preference ({job.location}, {job.remote_type})")
    if breakdown.get("experience_match", 0) >= 0.8:
        reasons.append(f"matches your experience level ({job.experience_level})")
    if breakdown.get("salary_match", 0) >= 0.9 and (job.salary_min or job.salary_max):
        reasons.append("meets your salary expectations")
    if feedback_adj > 0.02:
        reasons.append("boosted by your positive/saved interaction history")
    elif feedback_adj < -0.02:
        reasons.append("down-ranked based on your previous negative/dismiss feedback")

    summary = "; ".join(reasons) if reasons else "offers relevant domain alignment with your profile"
    gap_note = (
        f" Skill gaps to strengthen: {', '.join(missing_skills[:4])}."
        if missing_skills
        else " You cover all listed technical skills."
    )
    return f"Recommended because it {summary}.{gap_note} (Preference & skill alignment score, not a hiring probability.)"


def generate_personalized_recommendations(
    db: Session,
    user_id: uuid.UUID,
    *,
    query_context: Optional[str] = None,
    top_k: int = 10,
    weights: Optional[Dict[str, float]] = None,
    persist_history: bool = True,
    exclude_dismissed: bool = True,
) -> List[RecommendationItem]:
    """Rank active jobs for a candidate with explainable breakdowns and feedback personalization."""
    w = weights or DEFAULT_SCORING_WEIGHTS

    profile = db.query(CandidateProfile).filter(CandidateProfile.user_id == user_id).first()
    prefs = db.query(CareerPreference).filter(CareerPreference.user_id == user_id).first()
    user_skills = db.query(CandidateSkill).filter(CandidateSkill.user_id == user_id).all()

    candidate_skill_norms = {s.skill_name_normalized for s in user_skills}
    candidate_years = profile.years_of_experience if profile else 0
    preferred_roles = (prefs.preferred_roles if prefs else []) or []
    preferred_locations = (prefs.preferred_locations if prefs else []) or []
    remote_pref = prefs.remote_preference if prefs else "any"
    exp_level = prefs.experience_level if prefs else "entry_level"
    min_salary_pref = prefs.min_salary if prefs else None
    career_goals = prefs.career_goals if prefs else ""

    # Construct candidate semantic representation
    profile_parts = [
        query_context or "",
        profile.headline if profile and profile.headline else "",
        profile.resume_summary if profile and profile.resume_summary else "",
        f"Roles: {', '.join(preferred_roles)}" if preferred_roles else "",
        f"Skills: {', '.join(s.skill_name for s in user_skills)}" if user_skills else "",
        f"Goals: {career_goals}" if career_goals else "",
        f"Experience level: {exp_level}",
    ]
    candidate_text = " | ".join(p for p in profile_parts if p).strip() or "software engineering entry level internship"
    candidate_vec = get_embedding_service().embed_text(candidate_text)

    fb_profile: UserFeedbackProfile = build_user_feedback_profile(db, user_id)

    jobs = (
        db.query(Job)
        .options(joinedload(Job.skills), joinedload(Job.embedding_record))
        .filter(Job.is_active.is_(True))
        .all()
    )

    items: List[RecommendationItem] = []
    for job in jobs:
        if exclude_dismissed and job.id in fb_profile.dismissed_job_ids:
            continue

        # 1. Semantic relevance
        if job.embedding_record and job.embedding_record.embedding:
            sem_score = max(0.0, min(1.0, cosine_similarity(candidate_vec, job.embedding_record.embedding)))
        else:
            sem_score = 0.0

        # 2. Skill compatibility
        req_skills_display = [s.skill_name for s in job.skills]
        req_skill_norms = [s.skill_name_normalized for s in job.skills]
        matched: List[str] = []
        missing: List[str] = []
        for sk in job.skills:
            if sk.skill_name_normalized in candidate_skill_norms:
                matched.append(sk.skill_name)
            else:
                missing.append(sk.skill_name)

        if req_skill_norms:
            skill_score = len(matched) / float(len(req_skill_norms))
        else:
            skill_score = 0.5

        # 3-6. Structured preference compatibility
        role_score = _compute_role_score(preferred_roles, job.title)
        exp_score = _compute_experience_score(
            candidate_years, exp_level, job.experience_level, job.min_years_experience
        )
        loc_score = _compute_location_score(
            preferred_locations, remote_pref, job.location, job.remote_type
        )
        sal_score = _compute_salary_score(min_salary_pref, job.salary_min, job.salary_max)

        # 7. Transparent feedback personalization adjustment
        direct_fb = fb_profile.job_adjustments.get(job.id, 0.0)
        skill_fb_vals = [fb_profile.skill_affinities.get(norm, 0.0) for norm in req_skill_norms]
        skill_fb = sum(skill_fb_vals) / len(skill_fb_vals) if skill_fb_vals else 0.0
        feedback_adjustment = max(-0.15, min(0.15, direct_fb + skill_fb))

        base_score = (
            w["semantic_relevance"] * sem_score
            + w["skill_compatibility"] * skill_score
            + w["role_match"] * role_score
            + w["experience_match"] * exp_score
            + w["location_match"] * loc_score
            + w["salary_match"] * sal_score
        )
        final_score = round(max(0.0, min(1.0, base_score + feedback_adjustment)), 4)

        breakdown = {
            "semantic_relevance": round(sem_score, 4),
            "skill_compatibility": round(skill_score, 4),
            "role_match": round(role_score, 4),
            "experience_match": round(exp_score, 4),
            "location_match": round(loc_score, 4),
            "salary_match": round(sal_score, 4),
            "feedback_adjustment": round(feedback_adjustment, 4),
        }

        explanation = _build_explanation(job, matched, missing, breakdown, feedback_adjustment)

        items.append(
            RecommendationItem(
                job_id=job.id,
                external_id=job.external_id,
                title=job.title,
                company=job.company,
                description=job.description,
                location=job.location,
                remote_type=job.remote_type,
                experience_level=job.experience_level,
                salary_min=job.salary_min,
                salary_max=job.salary_max,
                salary_currency=job.salary_currency,
                application_url=job.application_url,
                is_synthetic=job.is_synthetic,
                required_skills=req_skills_display,
                matched_skills=matched,
                missing_skills=missing,
                recommendation_score=final_score,
                score_breakdown=breakdown,
                explanation=explanation,
            )
        )

    items.sort(key=lambda x: x.recommendation_score, reverse=True)
    top_items = items[:top_k]

    if persist_history and top_items:
        for item in top_items:
            db.add(
                RecommendationHistory(
                    user_id=user_id,
                    job_id=item.job_id,
                    query_context=query_context,
                    score=item.recommendation_score,
                    score_breakdown=item.score_breakdown,
                    matched_skills=item.matched_skills,
                    missing_skills=item.missing_skills,
                    explanation=item.explanation,
                )
            )
        db.commit()

    return top_items
