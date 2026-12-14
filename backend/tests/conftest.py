from __future__ import annotations

import os
from collections.abc import Generator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session, sessionmaker

TEST_DATABASE_URL = os.environ.get(
    "TEST_DATABASE_URL",
    "postgresql+psycopg://postgres:postgres@localhost:5433/ra_test",
)
os.environ.setdefault("DATABASE_URL", TEST_DATABASE_URL)
# Hermetic tests: never let a developer's backend/.env (which may point at Supabase)
# override the test database. is_supabase treats whitespace-only as "unset", so a
# single space disables the Supabase path without confusing pydantic (empty-string
# env vars fall through to the .env file).
os.environ["SUPABASE_DB_URL"] = " "
# TestClient speaks http://testserver; a Secure cookie (from a production .env) would
# never be sent back, so force plain cookies for the suite.
os.environ["COOKIE_SECURE"] = "false"

from app.db import Base, get_db  # noqa: E402, I001
from app.main import app  # noqa: E402

# Hermetic tests: never call the real Gemini API. Empty/absent env would still fall
# back to a developer's .env key, so force the client off directly (tests use CPU
# fallback, which is deterministic and network-free).
from app.config import settings as _settings  # noqa: E402
from app.services import generate as _generate  # noqa: E402

_settings.gemini_api_key = None
_generate._gemini.available = False

# Hermetic tests seed their own bundle when needed; never read the real corpus.
_settings.seed_enabled = False

engine = create_engine(TEST_DATABASE_URL, future=True)
TestingSessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


@pytest.fixture(scope="session", autouse=True)
def _prepare_schema() -> Generator[None, None, None]:
    # Drop enum types left behind so create_all is deterministic across runs.
    with engine.begin() as conn:
        conn.execute(text("DROP SCHEMA public CASCADE; CREATE SCHEMA public;"))
    Base.metadata.create_all(bind=engine)
    yield
    Base.metadata.drop_all(bind=engine)


@pytest.fixture(autouse=True)
def _clean_tables() -> Generator[None, None, None]:
    yield
    from app.core.ratelimit import limiter

    limiter._hits.clear()
    with engine.begin() as conn:
        tables = ", ".join(f'"{t.name}"' for t in reversed(Base.metadata.sorted_tables))
        conn.execute(text(f"TRUNCATE {tables} RESTART IDENTITY CASCADE"))


@pytest.fixture
def db() -> Generator[Session, None, None]:
    session = TestingSessionLocal()
    try:
        yield session
    finally:
        session.close()


@pytest.fixture
def client() -> Generator[TestClient, None, None]:
    def override_get_db() -> Generator[Session, None, None]:
        session = TestingSessionLocal()
        try:
            yield session
            session.commit()
        except Exception:
            session.rollback()
            raise
        finally:
            session.close()

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def register(client: TestClient, email: str, password: str = "password123") -> dict:
    response = client.post("/api/auth/register", json={"email": email, "password": password})
    assert response.status_code == 201, response.text
    return response.json()


def auth_headers(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}
