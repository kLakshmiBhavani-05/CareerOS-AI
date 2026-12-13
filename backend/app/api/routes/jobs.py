"""Job listing, creation, and CSV/sample dataset ingestion routes."""

from __future__ import annotations

import uuid
from typing import List, Optional

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile, status
from sqlalchemy.orm import Session

from backend.app.database import get_db
from backend.app.models.user import User
from backend.app.schemas.job import JobCreateRequest, JobIngestionSummary, JobResponse
from backend.app.services.job_ingestion import (
    ingest_jobs_from_csv_text,
    ingest_sample_dataset,
    upsert_job_record,
)
from backend.app.services.job_service import get_job_by_id, job_to_response, list_jobs
from backend.app.utils.security import get_current_user

router = APIRouter(prefix="/jobs", tags=["Jobs & Ingestion"])


@router.get("", response_model=List[JobResponse])
def get_jobs(
    experience_level: Optional[str] = Query(default=None),
    remote_type: Optional[str] = Query(default=None),
    location: Optional[str] = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
):
    jobs = list_jobs(
        db,
        experience_level=experience_level,
        remote_type=remote_type,
        location=location,
        limit=limit,
        offset=offset,
    )
    return [job_to_response(j) for j in jobs]


@router.get("/{job_id}", response_model=JobResponse)
def get_job_detail(job_id: uuid.UUID, db: Session = Depends(get_db)):
    job = get_job_by_id(db, job_id)
    if not job:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job not found")
    return job_to_response(job)


@router.post("", response_model=JobResponse, status_code=status.HTTP_201_CREATED)
def create_job(
    payload: JobCreateRequest,
    _current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    job, _ = upsert_job_record(db, payload, regenerate_embedding=True)
    return job_to_response(job)


@router.post("/ingest/csv", response_model=JobIngestionSummary)
async def ingest_csv(
    file: UploadFile = File(...),
    _current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if not file.filename or not file.filename.lower().endswith(".csv"):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Please upload a valid .csv file.")
    raw_bytes = await file.read()
    try:
        csv_text = raw_bytes.decode("utf-8")
    except UnicodeDecodeError:
        csv_text = raw_bytes.decode("latin-1")
    return ingest_jobs_from_csv_text(db, csv_text)


@router.post("/ingest/sample", response_model=JobIngestionSummary)
def ingest_sample_jobs(
    _current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return ingest_sample_dataset(db)
