"""Pytest fixtures for isolated backend unit and integration testing."""

from __future__ import annotations

import os
from typing import Generator

# Configure deterministic test environment before importing app modules
os.environ["LLM_PROVIDER"] = "mock"
os.environ["EMBEDDING_PROVIDER"] = "tfidf-fallback"
os.environ["APP_ENV"] = "test"
os.environ["SECRET_KEY"] = "test-secret-key-for-automated-pytest-suite-only-64-chars"

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session, sessionmaker

from backend.app.config import get_settings
from backend.app.database import Base, get_db
from backend.app import models  # noqa: F401
from backend.app.main import app
from backend.app.services.job_ingestion import ingest_sample_dataset


@pytest.fixture(scope="session")
def test_engine(tmp_path_factory):
    db_file = tmp_path_factory.mktemp("db") / "test_careeros.db"
    url = f"sqlite:///{db_file}"
    os.environ["DATABASE_URL"] = url
    get_settings.cache_clear()

    engine = create_engine(url, connect_args={"check_same_thread": False})

    @event.listens_for(engine, "connect")
    def _pragma(dbapi_conn, _record):
        cur = dbapi_conn.cursor()
        cur.execute("PRAGMA foreign_keys=ON")
        cur.close()

    Base.metadata.create_all(bind=engine)
    SessionMaker = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    db = SessionMaker()
    try:
        ingest_sample_dataset(db)
    finally:
        db.close()

    yield engine
    engine.dispose()


@pytest.fixture()
def db_session(test_engine) -> Generator[Session, None, None]:
    SessionMaker = sessionmaker(autocommit=False, autoflush=False, bind=test_engine)
    session = SessionMaker()
    try:
        yield session
    finally:
        session.close()


@pytest.fixture()
def client(db_session: Session) -> Generator[TestClient, None, None]:
    def _override_get_db():
        try:
            yield db_session
        finally:
            pass

    app.dependency_overrides[get_db] = _override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def register_and_login(client: TestClient, email: str, full_name: str, password: str = "StrongPass123!") -> dict:
    reg = client.post(
        "/api/v1/auth/register",
        json={"email": email, "full_name": full_name, "password": password},
    )
    assert reg.status_code in (200, 201, 409)
    login = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": password},
    )
    assert login.status_code == 200
    token = login.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}
