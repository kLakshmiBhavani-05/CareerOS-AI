"""Job ingestion, validation, normalization, deduplication, and incremental embedding updates."""

from __future__ import annotations

import csv
import io
import logging
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple

from pydantic import BaseModel, Field, ValidationError
from sqlalchemy.orm import Session

from backend.app.models.job import Job, JobEmbedding, JobSkill
from backend.app.schemas.job import JobCreateRequest, JobIngestionSummary
from backend.app.search.embeddings import get_embedding_service
from backend.app.utils.text import (
    compute_sha256,
    extract_skills_from_text,
    normalize_skill,
    normalize_text,
    normalize_whitespace,
)

logger = logging.getLogger("careeros.ingestion")


class CSVJobRow(BaseModel):
    external_id: Optional[str] = None
    title: str = Field(..., min_length=2)
    company: str = Field(..., min_length=1)
    location: str = Field(..., min_length=1)
    remote_type: str = "onsite"
    experience_level: str = "entry_level"
    min_years_experience: int = 0
    salary_min: Optional[int] = None
    salary_max: Optional[int] = None
    salary_currency: str = "USD"
    employment_type: str = "full_time"
    skills: str = ""
    description: str = Field(..., min_length=10)
    requirements: Optional[str] = None
    application_url: Optional[str] = None
    source: str = "csv_import"
    is_synthetic: bool = True


def _build_job_embedding_text(title: str, company: str, location: str, skills: List[str], description: str, requirements: Optional[str]) -> str:
    parts = [
        f"Title: {title}",
        f"Company: {company}",
        f"Location: {location}",
        f"Skills: {', '.join(skills)}",
        f"Description: {description}",
    ]
    if requirements:
        parts.append(f"Requirements: {requirements}")
    return "\n".join(parts)


def _compute_content_hash(title_norm: str, company_norm: str, location_norm: str, desc_norm: str) -> str:
    return compute_sha256(f"{title_norm}|{company_norm}|{location_norm}|{desc_norm}")


def upsert_job_record(
    db: Session,
    data: JobCreateRequest,
    regenerate_embedding: bool = True,
) -> Tuple[Job, str]:
    """
    Create or incrementally update a job record with duplicate detection.
    Returns (job, action) where action is 'created', 'updated', or 'duplicate'.
    """
    title_clean = normalize_whitespace(data.title)
    company_clean = normalize_whitespace(data.company)
    location_clean = normalize_whitespace(data.location)
    desc_clean = normalize_whitespace(data.description)
    req_clean = normalize_whitespace(data.requirements) if data.requirements else None

    title_norm = normalize_text(title_clean)
    company_norm = normalize_text(company_clean)
    location_norm = normalize_text(location_clean)
    desc_norm = normalize_text(desc_clean)

    content_hash = _compute_content_hash(title_norm, company_norm, location_norm, desc_norm)

    # Check by external_id first, then content_hash
    existing: Optional[Job] = None
    if data.external_id:
        existing = db.query(Job).filter(Job.external_id == data.external_id.strip()).first()
    if existing is None:
        existing = db.query(Job).filter(Job.content_hash == content_hash).first()

    extracted_skill_norms = extract_skills_from_text(
        f"{title_clean} {desc_clean} {req_clean or ''}",
        explicit_skills=data.skills,
    )
    # Preserve display names for explicit skills where possible
    display_map: Dict[str, str] = {}
    for sk in data.skills:
        norm = normalize_skill(sk)
        if norm:
            display_map[norm] = normalize_whitespace(sk)
    for norm in extracted_skill_norms:
        if norm not in display_map:
            display_map[norm] = norm.upper() if len(norm) <= 3 else norm.title()

    embed_text = _build_job_embedding_text(
        title_clean, company_clean, location_clean, list(display_map.values()), desc_clean, req_clean
    )
    embed_text_hash = compute_sha256(embed_text)

    if existing is not None:
        if existing.content_hash == content_hash and (
            existing.embedding_record is not None and existing.embedding_record.text_hash == embed_text_hash
        ):
            return existing, "duplicate"

        existing.title = title_clean
        existing.title_normalized = title_norm
        existing.company = company_clean
        existing.company_normalized = company_norm
        existing.location = location_clean
        existing.remote_type = data.remote_type
        existing.experience_level = data.experience_level
        existing.min_years_experience = data.min_years_experience
        existing.salary_min = data.salary_min
        existing.salary_max = data.salary_max
        existing.salary_currency = data.salary_currency
        existing.employment_type = data.employment_type
        existing.description = desc_clean
        existing.description_normalized = desc_norm
        existing.requirements = req_clean
        existing.application_url = data.application_url
        existing.source = data.source
        existing.is_synthetic = data.is_synthetic
        existing.content_hash = content_hash
        existing.is_active = True
        existing.last_updated_at = datetime.now(timezone.utc)

        # Refresh normalized skills
        db.query(JobSkill).filter(JobSkill.job_id == existing.id).delete()
        for norm, display in display_map.items():
            db.add(
                JobSkill(
                    job_id=existing.id,
                    skill_name=display,
                    skill_name_normalized=norm,
                    is_required=True,
                )
            )

        if regenerate_embedding:
            _upsert_job_embedding(db, existing, embed_text, embed_text_hash)

        db.commit()
        db.refresh(existing)
        return existing, "updated"

    job = Job(
        external_id=data.external_id.strip() if data.external_id else None,
        content_hash=content_hash,
        title=title_clean,
        title_normalized=title_norm,
        company=company_clean,
        company_normalized=company_norm,
        location=location_clean,
        remote_type=data.remote_type,
        experience_level=data.experience_level,
        min_years_experience=data.min_years_experience,
        salary_min=data.salary_min,
        salary_max=data.salary_max,
        salary_currency=data.salary_currency,
        employment_type=data.employment_type,
        description=desc_clean,
        description_normalized=desc_norm,
        requirements=req_clean,
        application_url=data.application_url,
        source=data.source,
        is_synthetic=data.is_synthetic,
        is_active=True,
        last_updated_at=datetime.now(timezone.utc),
    )
    db.add(job)
    db.flush()

    for norm, display in display_map.items():
        db.add(
            JobSkill(
                job_id=job.id,
                skill_name=display,
                skill_name_normalized=norm,
                is_required=True,
            )
        )

    if regenerate_embedding:
        _upsert_job_embedding(db, job, embed_text, embed_text_hash)

    db.commit()
    db.refresh(job)
    return job, "created"


def _upsert_job_embedding(db: Session, job: Job, embed_text: str, text_hash: str) -> None:
    existing_emb = db.query(JobEmbedding).filter(JobEmbedding.job_id == job.id).first()
    if existing_emb and existing_emb.text_hash == text_hash:
        return
    emb_service = get_embedding_service()
    vector = emb_service.embed_text(embed_text)
    if existing_emb:
        existing_emb.embedding = vector
        existing_emb.text_hash = text_hash
        existing_emb.model_name = emb_service.model_label
        existing_emb.updated_at = datetime.now(timezone.utc)
    else:
        db.add(
            JobEmbedding(
                job_id=job.id,
                model_name=emb_service.model_label,
                text_hash=text_hash,
                embedding=vector,
            )
        )


def _parse_int(val: Any) -> Optional[int]:
    if val is None or str(val).strip() == "":
        return None
    return int(float(str(val).strip()))


def _parse_bool(val: Any, default: bool = True) -> bool:
    if val is None or str(val).strip() == "":
        return default
    return str(val).strip().lower() in {"1", "true", "yes", "y"}


def ingest_jobs_from_csv_rows(db: Session, rows: Iterable[Dict[str, Any]]) -> JobIngestionSummary:
    total = 0
    created = 0
    updated = 0
    duplicates = 0
    errors: List[str] = []

    for idx, raw_row in enumerate(rows, start=1):
        total += 1
        try:
            parsed = CSVJobRow(
                external_id=raw_row.get("external_id") or None,
                title=raw_row.get("title", ""),
                company=raw_row.get("company", ""),
                location=raw_row.get("location", ""),
                remote_type=(raw_row.get("remote_type") or "onsite").strip().lower(),
                experience_level=(raw_row.get("experience_level") or "entry_level").strip().lower(),
                min_years_experience=_parse_int(raw_row.get("min_years_experience")) or 0,
                salary_min=_parse_int(raw_row.get("salary_min")),
                salary_max=_parse_int(raw_row.get("salary_max")),
                salary_currency=(raw_row.get("salary_currency") or "USD").strip().upper(),
                employment_type=(raw_row.get("employment_type") or "full_time").strip().lower(),
                skills=raw_row.get("skills") or "",
                description=raw_row.get("description") or "",
                requirements=raw_row.get("requirements") or None,
                application_url=raw_row.get("application_url") or None,
                source=(raw_row.get("source") or "csv_import").strip(),
                is_synthetic=_parse_bool(raw_row.get("is_synthetic"), default=True),
            )
            skills_list = [s.strip() for s in parsed.skills.split(",") if s.strip()]
            job_req = JobCreateRequest(
                external_id=parsed.external_id,
                title=parsed.title,
                company=parsed.company,
                location=parsed.location,
                remote_type=parsed.remote_type if parsed.remote_type in {"remote", "hybrid", "onsite"} else "onsite",
                experience_level=parsed.experience_level
                if parsed.experience_level in {"internship", "entry_level", "mid_level", "senior"}
                else "entry_level",
                min_years_experience=max(0, parsed.min_years_experience),
                salary_min=parsed.salary_min,
                salary_max=parsed.salary_max,
                salary_currency=parsed.salary_currency,
                employment_type=parsed.employment_type,
                skills=skills_list,
                description=parsed.description,
                requirements=parsed.requirements,
                application_url=parsed.application_url,
                source=parsed.source,
                is_synthetic=parsed.is_synthetic,
            )
            _, action = upsert_job_record(db, job_req, regenerate_embedding=True)
            if action == "created":
                created += 1
            elif action == "updated":
                updated += 1
            else:
                duplicates += 1
        except (ValidationError, ValueError) as exc:
            errors.append(f"Row {idx}: {exc}")
        except Exception as exc:
            db.rollback()
            errors.append(f"Row {idx}: unexpected error {exc}")

    return JobIngestionSummary(
        total_processed=total,
        created=created,
        updated=updated,
        duplicates_skipped=duplicates,
        errors=errors,
    )


def ingest_jobs_from_csv_text(db: Session, csv_text: str) -> JobIngestionSummary:
    reader = csv.DictReader(io.StringIO(csv_text))
    return ingest_jobs_from_csv_rows(db, reader)


def ingest_sample_dataset(db: Session, csv_path: Optional[Path] = None) -> JobIngestionSummary:
    target = csv_path or (Path(__file__).resolve().parents[3] / "data" / "sample_jobs.csv")
    if not target.exists():
        return JobIngestionSummary(
            total_processed=0,
            created=0,
            updated=0,
            duplicates_skipped=0,
            errors=[f"Sample dataset not found at {target}"],
        )
    content = target.read_text(encoding="utf-8")
    return ingest_jobs_from_csv_text(db, content)


def mark_expired_jobs(db: Session, now: Optional[datetime] = None) -> int:
    current = now or datetime.now(timezone.utc)
    expired = (
        db.query(Job)
        .filter(Job.is_active.is_(True), Job.expires_at.isnot(None), Job.expires_at < current)
        .all()
    )
    for job in expired:
        job.is_active = False
    if expired:
        db.commit()
    return len(expired)
