"""Transparent, damped feedback-driven personalization signals."""

from __future__ import annotations

import math
import uuid
from dataclasses import dataclass, field
from typing import Dict

from sqlalchemy.orm import Session, joinedload

from backend.app.models.interaction import JobFeedback, SavedJob
from backend.app.models.job import Job

FEEDBACK_WEIGHTS: Dict[str, float] = {
    "positive": 1.0,
    "saved": 0.8,
    "applied": 1.2,
    "negative": -1.0,
    "dismissed": -1.2,
}


@dataclass
class UserFeedbackProfile:
    job_adjustments: Dict[uuid.UUID, float] = field(default_factory=dict)
    skill_affinities: Dict[str, float] = field(default_factory=dict)
    dismissed_job_ids: set[uuid.UUID] = field(default_factory=set)
    total_interactions: int = 0


def build_user_feedback_profile(db: Session, user_id: uuid.UUID) -> UserFeedbackProfile:
    """
    Aggregate saved jobs and explicit feedback into bounded, transparent adjustments.
    Uses tanh damping so a single interaction cannot swing rankings excessively.
    """
    profile = UserFeedbackProfile()

    feedback_rows = db.query(JobFeedback).filter(JobFeedback.user_id == user_id).all()
    saved_rows = db.query(SavedJob).filter(SavedJob.user_id == user_id).all()

    raw_job_signals: Dict[uuid.UUID, float] = {}
    raw_skill_signals: Dict[str, float] = {}

    for fb in feedback_rows:
        profile.total_interactions += 1
        weight = fb.signal_weight if fb.signal_weight is not None else FEEDBACK_WEIGHTS.get(fb.feedback_type, 0.0)
        if fb.feedback_type in ("negative", "dismissed"):
            weight = -abs(weight) if weight > 0 else weight
            if fb.feedback_type == "dismissed":
                profile.dismissed_job_ids.add(fb.job_id)
        raw_job_signals[fb.job_id] = raw_job_signals.get(fb.job_id, 0.0) + weight

    for sv in saved_rows:
        profile.total_interactions += 1
        bonus = 1.0 if sv.application_status in ("applied", "interviewing", "offer") else 0.7
        raw_job_signals[sv.job_id] = raw_job_signals.get(sv.job_id, 0.0) + bonus

    if not raw_job_signals:
        return profile

    jobs_by_id = {
        j.id: j
        for j in db.query(Job)
        .options(joinedload(Job.skills))
        .filter(Job.id.in_(list(raw_job_signals.keys())))
        .all()
    }

    for job_id, raw_score in raw_job_signals.items():
        # Damped direct job adjustment in [-0.15, +0.15]
        profile.job_adjustments[job_id] = round(0.15 * math.tanh(raw_score / 2.0), 4)
        job = jobs_by_id.get(job_id)
        if job:
            for sk in job.skills:
                raw_skill_signals[sk.skill_name_normalized] = (
                    raw_skill_signals.get(sk.skill_name_normalized, 0.0) + raw_score
                )

    for skill_norm, raw_sk in raw_skill_signals.items():
        # Damped per-skill affinity in [-0.08, +0.08]
        profile.skill_affinities[skill_norm] = round(0.08 * math.tanh(raw_sk / 3.0), 4)

    return profile


def record_feedback(
    db: Session,
    user_id: uuid.UUID,
    job_id: uuid.UUID,
    feedback_type: str,
    reason: str | None = None,
) -> JobFeedback:
    weight = FEEDBACK_WEIGHTS.get(feedback_type, 0.5)
    entry = JobFeedback(
        user_id=user_id,
        job_id=job_id,
        feedback_type=feedback_type,
        signal_weight=weight,
        reason=reason,
    )
    db.add(entry)
    db.commit()
    db.refresh(entry)
    return entry
