from __future__ import annotations

import os
import subprocess
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

BACKEND = Path(__file__).resolve().parents[1]
os.environ.setdefault("DATABASE_URL", "postgresql+psycopg://postgres:postgres@localhost:5432/dor_test")
os.environ.setdefault("SARVAM_API_KEY", "")
os.environ.setdefault("LOCAL_STORAGE_DIR", "/tmp/dor_test_media")
os.environ.setdefault("PUBLIC_API_URL", "http://testserver")
os.environ.setdefault("FRONTEND_URL", "http://testserver")
os.environ.setdefault("SECRET_KEY", "test-secret-key-that-is-long-enough-for-hs256-signing")
os.environ.setdefault("RATE_LIMIT_ENABLED", "false")
os.environ.setdefault("ENABLE_SCHEDULER", "false")
os.environ.setdefault("ENABLE_INLINE_JOBS", "true")
os.environ.setdefault("RESET_TOKEN_ECHO", "true")
os.environ.setdefault("DEBUG", "true")
os.environ.setdefault("VIDEO_WIDTH", "720")
os.environ.setdefault("VIDEO_HEIGHT", "1280")


@pytest.fixture(scope="session", autouse=True)
def migrated_database():
    env = os.environ.copy()
    subprocess.run(["alembic", "upgrade", "head"], cwd=BACKEND, env=env, check=True, capture_output=True, text=True)
    yield


@pytest.fixture(scope="session")
def client(migrated_database):
    from app.main import app

    with TestClient(app) as test_client:
        yield test_client


def auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}
