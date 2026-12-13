"""Persistent structured memory management separated from conversation logs."""

from __future__ import annotations

import uuid
from typing import Dict, List, Optional

from sqlalchemy.orm import Session

from backend.app.models.agent import AgentMemory
from backend.app.models.user import CandidateSkill, CareerPreference
from backend.app.utils.text import normalize_skill, normalize_whitespace


def list_user_memories(
    db: Session,
    user_id: uuid.UUID,
    memory_type: Optional[str] = None,
) -> List[AgentMemory]:
    query = db.query(AgentMemory).filter(
        AgentMemory.user_id == user_id,
        AgentMemory.is_active.is_(True),
    )
    if memory_type:
        query = query.filter(AgentMemory.memory_type == memory_type)
    return query.order_by(AgentMemory.updated_at.desc()).all()


def upsert_memory(
    db: Session,
    user_id: uuid.UUID,
    *,
    memory_type: str,
    memory_key: str,
    memory_value: str,
    confidence: float = 1.0,
    source: str = "user_explicit",
) -> AgentMemory:
    key_clean = normalize_whitespace(memory_key).lower()
    val_clean = normalize_whitespace(memory_value)

    existing = (
        db.query(AgentMemory)
        .filter(
            AgentMemory.user_id == user_id,
            AgentMemory.memory_type == memory_type,
            AgentMemory.memory_key == key_clean,
        )
        .first()
    )
    if existing:
        existing.memory_value = val_clean
        existing.confidence = confidence
        existing.source = source
        existing.is_active = True
        db.commit()
        db.refresh(existing)
        return existing

    mem = AgentMemory(
        user_id=user_id,
        memory_type=memory_type,
        memory_key=key_clean,
        memory_value=val_clean,
        confidence=confidence,
        source=source,
        is_active=True,
    )
    db.add(mem)
    db.commit()
    db.refresh(mem)
    return mem


def delete_memory(db: Session, user_id: uuid.UUID, memory_id: uuid.UUID) -> bool:
    """User-scoped delete: only deletes if the memory belongs to user_id."""
    mem = (
        db.query(AgentMemory)
        .filter(AgentMemory.id == memory_id, AgentMemory.user_id == user_id)
        .first()
    )
    if not mem:
        return False
    db.delete(mem)
    db.commit()
    return True


def delete_memory_by_key(db: Session, user_id: uuid.UUID, memory_type: str, memory_key: str) -> bool:
    key_clean = normalize_whitespace(memory_key).lower()
    mem = (
        db.query(AgentMemory)
        .filter(
            AgentMemory.user_id == user_id,
            AgentMemory.memory_type == memory_type,
            AgentMemory.memory_key == key_clean,
        )
        .first()
    )
    if not mem:
        return False
    db.delete(mem)
    db.commit()
    return True


def sync_extracted_preferences_to_memory(
    db: Session,
    user_id: uuid.UUID,
    extracted: Dict[str, object],
) -> List[AgentMemory]:
    """Persist structured preferences extracted by the agent into both AgentMemory and user profile/prefs."""
    saved: List[AgentMemory] = []

    skills = extracted.get("skills") or []
    if isinstance(skills, list) and skills:
        for sk in skills:
            sk_str = normalize_whitespace(str(sk))
            norm = normalize_skill(sk_str)
            if not norm:
                continue
            saved.append(
                upsert_memory(
                    db,
                    user_id,
                    memory_type="skill",
                    memory_key=norm,
                    memory_value=sk_str,
                    source="agent_extracted",
                )
            )
            existing_skill = (
                db.query(CandidateSkill)
                .filter(CandidateSkill.user_id == user_id, CandidateSkill.skill_name_normalized == norm)
                .first()
            )
            if not existing_skill:
                db.add(
                    CandidateSkill(
                        user_id=user_id,
                        skill_name=sk_str,
                        skill_name_normalized=norm,
                        proficiency="intermediate",
                    )
                )

    prefs = db.query(CareerPreference).filter(CareerPreference.user_id == user_id).first()
    if not prefs:
        prefs = CareerPreference(user_id=user_id)
        db.add(prefs)
        db.flush()

    roles = extracted.get("roles") or []
    if isinstance(roles, list) and roles:
        merged_roles = list(dict.fromkeys([*(prefs.preferred_roles or []), *[str(r) for r in roles]]))
        prefs.preferred_roles = merged_roles
        for role in roles:
            saved.append(
                upsert_memory(
                    db,
                    user_id,
                    memory_type="role",
                    memory_key=str(role).lower(),
                    memory_value=str(role),
                    source="agent_extracted",
                )
            )

    locations = extracted.get("locations") or []
    if isinstance(locations, list) and locations:
        merged_locs = list(dict.fromkeys([*(prefs.preferred_locations or []), *[str(l) for l in locations]]))
        prefs.preferred_locations = merged_locs
        for loc in locations:
            saved.append(
                upsert_memory(
                    db,
                    user_id,
                    memory_type="location",
                    memory_key=str(loc).lower(),
                    memory_value=str(loc),
                    source="agent_extracted",
                )
            )

    min_salary = extracted.get("min_salary")
    if isinstance(min_salary, int) and min_salary > 0:
        prefs.min_salary = min_salary
        saved.append(
            upsert_memory(
                db,
                user_id,
                memory_type="salary",
                memory_key="min_salary",
                memory_value=str(min_salary),
                source="agent_extracted",
            )
        )

    exp_level = extracted.get("experience_level")
    if isinstance(exp_level, str) and exp_level in {"internship", "entry_level", "mid_level", "senior"}:
        prefs.experience_level = exp_level
        saved.append(
            upsert_memory(
                db,
                user_id,
                memory_type="goal",
                memory_key="experience_level",
                memory_value=exp_level,
                source="agent_extracted",
            )
        )

    remote_pref = extracted.get("remote_type")
    if isinstance(remote_pref, str) and remote_pref in {"remote", "hybrid", "onsite"}:
        prefs.remote_preference = remote_pref

    db.commit()
    return saved


def build_memory_context_summary(db: Session, user_id: uuid.UUID) -> Dict[str, object]:
    """Assemble structured memory + profile + preference snapshot for agent reasoning."""
    memories = list_user_memories(db, user_id)
    prefs = db.query(CareerPreference).filter(CareerPreference.user_id == user_id).first()
    skills = db.query(CandidateSkill).filter(CandidateSkill.user_id == user_id).all()

    grouped: Dict[str, List[str]] = {"skill": [], "role": [], "location": [], "salary": [], "goal": [], "note": []}
    for m in memories:
        grouped.setdefault(m.memory_type, []).append(m.memory_value)

    all_skills = list(dict.fromkeys([s.skill_name for s in skills] + grouped.get("skill", [])))
    all_roles = list(dict.fromkeys((prefs.preferred_roles if prefs else []) + grouped.get("role", [])))
    all_locations = list(dict.fromkeys((prefs.preferred_locations if prefs else []) + grouped.get("location", [])))

    return {
        "skills": all_skills,
        "preferred_roles": all_roles,
        "preferred_locations": all_locations,
        "remote_preference": prefs.remote_preference if prefs else "any",
        "experience_level": prefs.experience_level if prefs else "entry_level",
        "min_salary": prefs.min_salary if prefs else None,
        "career_goals": prefs.career_goals if prefs else None,
        "notes": grouped.get("note", []),
        "memory_count": len(memories),
    }
