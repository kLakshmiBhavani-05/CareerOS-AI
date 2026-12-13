"""Job query and serialization helpers."""

from __future__ import annotations

import uuid
from typing import List, Optional

from sqlalchemy.orm import Session, joinedload

from backend.app.models.job import Job
from backend.app.schemas.job import JobResponse


def job_to_response(job: Job) -> JobResponse:
    return JobResponse(
        id=job.id,
        external_id=job.external_id,
        title=job.title,
        company=job.company,
        location=job.location,
        remote_type=job.remote_type,
        experience_level=job.experience_level,
        min_years_experience=job.min_years_experience,
        salary_min=job.salary_min,
        salary_max=job.salary_max,
        salary_currency=job.salary_currency,
        employment_type=job.employment_type,
        description=job.description,
        requirements=job.requirements,
        application_url=job.application_url,
        source=job.source,
        is_synthetic=job.is_synthetic,
        is_active=job.is_active,
        skills=[s.skill_name for s in job.skills],
        last_updated_at=job.last_updated_at,
    )


def list_jobs(
    db: Session,
    *,
    active_only: bool = True,
    experience_level: Optional[str] = None,
    remote_type: Optional[str] = None,
    location: Optional[str] = None,
    limit: int = 50,
    offset: int = 0,
) -> List[Job]:
    query = db.query(Job).options(joinedload(Job.skills))
    if active_only:
        query = query.filter(Job.is_active.is_(True))
    if experience_level:
        query = query.filter(Job.experience_level == experience_level)
    if remote_type:
        query = query.filter(Job.remote_type == remote_type)
    if location:
        query = query.filter(Job.location.ilike(f"%{location.strip()}%"))
    return query.order_by(Job.last_updated_at.desc()).offset(offset).limit(limit).all()


def get_job_by_id(db: Session, job_id: uuid.UUID) -> Optional[Job]:
    return (
        db.query(Job)
        .options(joinedload(Job.skills), joinedload(Job.embedding_record))
        .filter(Job.id == job_id)
        .first()
    )
