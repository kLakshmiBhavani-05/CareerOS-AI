"""CareerOS AI FastAPI application entrypoint."""

from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text

from backend.app.api.routes import (
    agent,
    auth,
    evaluation,
    feedback,
    jobs,
    memory,
    preferences,
    profiles,
    recommendations,
    search,
)
from backend.app.config import get_settings
from backend.app.database import SessionLocal, engine, init_db
from backend.app.models.job import Job
from backend.app.rag.generator import LLMClient
from backend.app.search.embeddings import get_embedding_service
from backend.app.services.job_ingestion import ingest_sample_dataset
from backend.app.utils.logging_config import setup_logging

settings = get_settings()
logger = setup_logging(settings.DEBUG)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    logger.info("Starting %s in %s mode", settings.APP_NAME, settings.APP_ENV)
    init_db(engine)
    db = SessionLocal()
    try:
        job_count = db.query(Job).count()
        if job_count == 0:
            summary = ingest_sample_dataset(db)
            logger.info(
                "Auto-ingested synthetic sample jobs: created=%d errors=%d",
                summary.created,
                len(summary.errors),
            )
    finally:
        db.close()
    yield
    logger.info("Shutting down %s", settings.APP_NAME)


app = FastAPI(
    title=settings.APP_NAME,
    version="1.0.0",
    description=(
        "Autonomous Career Agent with Hybrid Semantic Job Discovery, Persistent Memory, "
        "Explainable Personalized Ranking, Grounded RAG, and Repeatable LLM Evaluation."
    ),
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(Exception)
async def unhandled_exception_handler(_request: Request, exc: Exception):
    logger.exception("Unhandled application exception")
    return JSONResponse(
        status_code=500,
        content={"detail": "An internal server error occurred."},
    )

prefix = settings.API_V1_PREFIX
app.include_router(auth.router, prefix=prefix)
app.include_router(profiles.router, prefix=prefix)
app.include_router(preferences.router, prefix=prefix)
app.include_router(jobs.router, prefix=prefix)
app.include_router(search.router, prefix=prefix)
app.include_router(recommendations.router, prefix=prefix)
app.include_router(agent.router, prefix=prefix)
app.include_router(memory.router, prefix=prefix)
app.include_router(feedback.router, prefix=prefix)
app.include_router(evaluation.router, prefix=prefix)


@app.get("/health", tags=["Health"])
@app.get(f"{prefix}/health", tags=["Health"])
def health_check():
    db_ok = False
    job_count = 0
    db = SessionLocal()
    try:
        db.execute(text("SELECT 1"))
        db_ok = True
        job_count = db.query(Job).filter(Job.is_active.is_(True)).count()
    except Exception as exc:  # pragma: no cover
        logger.error("Health check DB error: %s", exc)
    finally:
        db.close()

    return {
        "status": "healthy" if db_ok else "degraded",
        "app": settings.APP_NAME,
        "environment": settings.APP_ENV,
        "database_connected": db_ok,
        "database_dialect": engine.dialect.name,
        "active_jobs": job_count,
        "llm_provider": LLMClient().active_provider,
        "embedding_model": get_embedding_service().model_label,
        "embedding": get_embedding_service().health,
    }


@app.get("/ready", tags=["Health"])
@app.get(f"{prefix}/ready", tags=["Health"])
def readiness_check():
    try:
        db = SessionLocal()
        db.execute(text("SELECT 1"))
        db.close()
        return {
            "status": "ready",
            "database": "ready",
            "embedding": get_embedding_service().health,
        }
    except Exception as exc:
        logger.error("Readiness database check failed: %s", exc)
        return JSONResponse(
            status_code=503,
            content={
                "status": "not_ready",
                "database": "unavailable",
            },
        )
