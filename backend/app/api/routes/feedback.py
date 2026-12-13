"""Saved jobs, application status tracking, and recommendation feedback routes."""

from __future__ import annotations

import uuid
from typing import List

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from backend.app.database import get_db
from backend.app.models.interaction import JobFeedback, SavedJob
from backend.app.models.job import Job
from backend.app.models.user import User
from backend.app.recommendations.personalization import record_feedback
from backend.app.schemas.interaction import (
    JobFeedbackRequest,
    JobFeedbackResponse,
    SaveJobRequest,
    SavedJobResponse,
    UpdateSavedJobStatusRequest,
)
from backend.app.services.job_service import get_job_by_id, job_to_response
from backend.app.utils.security import get_current_user

router = APIRouter(prefix="/feedback", tags=["Saved Jobs & Feedback"])


@router.get("/saved-jobs", response_model=List[SavedJobResponse])
def list_saved_jobs(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    saved_rows = (
        db.query(SavedJob)
        .filter(SavedJob.user_id == current_user.id)
        .order_by(SavedJob.updated_at.desc())
        .all()
    )
    results: List[SavedJobResponse] = []
    for row in saved_rows:
        job = get_job_by_id(db, row.job_id)
        results.append(
            SavedJobResponse(
                id=row.id,
                job_id=row.job_id,
                application_status=row.application_status,
                notes=row.notes,
                created_at=row.created_at,
                updated_at=row.updated_at,
                job=job_to_response(job) if job else None,
            )
        )
    return results


@router.post("/saved-jobs", response_model=SavedJobResponse, status_code=status.HTTP_201_CREATED)
def save_job(
    payload: SaveJobRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    job = get_job_by_id(db, payload.job_id)
    if not job:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job not found")

    existing = (
        db.query(SavedJob)
        .filter(SavedJob.user_id == current_user.id, SavedJob.job_id == payload.job_id)
        .first()
    )
    if existing:
        existing.application_status = payload.application_status
        if payload.notes is not None:
            existing.notes = payload.notes
        db.commit()
        db.refresh(existing)
        saved = existing
    else:
        saved = SavedJob(
            user_id=current_user.id,
            job_id=payload.job_id,
            application_status=payload.application_status,
            notes=payload.notes,
        )
        db.add(saved)
        db.commit()
        db.refresh(saved)
        record_feedback(db, current_user.id, payload.job_id, "saved", reason="Saved opportunity")

    return SavedJobResponse(
        id=saved.id,
        job_id=saved.job_id,
        application_status=saved.application_status,
        notes=saved.notes,
        created_at=saved.created_at,
        updated_at=saved.updated_at,
        job=job_to_response(job),
    )


@router.patch("/saved-jobs/{saved_job_id}", response_model=SavedJobResponse)
def update_saved_job_status(
    saved_job_id: uuid.UUID,
    payload: UpdateSavedJobStatusRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    saved = (
        db.query(SavedJob)
        .filter(SavedJob.id == saved_job_id, SavedJob.user_id == current_user.id)
        .first()
    )
    if not saved:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Saved job not found")

    saved.application_status = payload.application_status
    if payload.notes is not None:
        saved.notes = payload.notes
    db.commit()
    db.refresh(saved)

    if payload.application_status == "applied":
        record_feedback(db, current_user.id, saved.job_id, "applied", reason="Status updated to applied")

    job = get_job_by_id(db, saved.job_id)
    return SavedJobResponse(
        id=saved.id,
        job_id=saved.job_id,
        application_status=saved.application_status,
        notes=saved.notes,
        created_at=saved.created_at,
        updated_at=saved.updated_at,
        job=job_to_response(job) if job else None,
    )


@router.delete("/saved-jobs/{saved_job_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_saved_job(
    saved_job_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    saved = (
        db.query(SavedJob)
        .filter(SavedJob.id == saved_job_id, SavedJob.user_id == current_user.id)
        .first()
    )
    if not saved:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Saved job not found")
    db.delete(saved)
    db.commit()
    return None


@router.post("", response_model=JobFeedbackResponse, status_code=status.HTTP_201_CREATED)
def submit_feedback(
    payload: JobFeedbackRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    job = db.query(Job).filter(Job.id == payload.job_id).first()
    if not job:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job not found")
    return record_feedback(db, current_user.id, payload.job_id, payload.feedback_type, reason=payload.reason)


@router.get("", response_model=List[JobFeedbackResponse])
def list_my_feedback(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return (
        db.query(JobFeedback)
        .filter(JobFeedback.user_id == current_user.id)
        .order_by(JobFeedback.created_at.desc())
        .all()
    )
