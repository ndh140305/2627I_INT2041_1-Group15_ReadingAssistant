"""Unit tests for app.config: URL normalization, DB backend choice, rate-limit parsing."""

from __future__ import annotations

import pytest

from app.config import Settings, _normalize_db_url, parse_rate_limit

DOCKER_URL = "postgresql+psycopg://postgres:postgres@localhost:5432/reading_assistant"


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        (
            "postgres://u:p@host:5432/db",
            "postgresql+psycopg://u:p@host:5432/db?sslmode=require",
        ),
        (
            "postgresql://u:p@host:5432/db",
            "postgresql+psycopg://u:p@host:5432/db?sslmode=require",
        ),
        (
            "postgresql+psycopg://u:p@host:5432/db",
            "postgresql+psycopg://u:p@host:5432/db?sslmode=require",
        ),
        (
            "postgresql+psycopg://u:p@host:5432/db?sslmode=require",
            "postgresql+psycopg://u:p@host:5432/db?sslmode=require",
        ),
        (
            "postgresql://u:p@host:6543/db?pgbouncer=true",
            "postgresql+psycopg://u:p@host:6543/db?pgbouncer=true&sslmode=require",
        ),
        ("  postgres://u:p@host/db  ", "postgresql+psycopg://u:p@host/db?sslmode=require"),
    ],
)
def test_normalize_db_url(raw: str, expected: str) -> None:
    assert _normalize_db_url(raw) == expected


def test_settings_defaults_to_docker_when_no_supabase() -> None:
    settings = Settings(database_url=DOCKER_URL, supabase_db_url=None)
    assert settings.is_supabase is False
    assert settings.resolved_database_url == DOCKER_URL
    assert settings.db_connect_args == {}


def test_settings_blank_supabase_is_docker() -> None:
    settings = Settings(database_url=DOCKER_URL, supabase_db_url="   ")
    assert settings.is_supabase is False
    assert settings.resolved_database_url == DOCKER_URL


def test_settings_supabase_overrides_and_sets_connect_args() -> None:
    settings = Settings(
        database_url=DOCKER_URL,
        supabase_db_url="postgresql://u:p@aws-1-ap-southeast-2.pooler.supabase.com:6543/postgres",
    )
    assert settings.is_supabase is True
    assert settings.resolved_database_url.startswith("postgresql+psycopg://")
    assert "sslmode=require" in settings.resolved_database_url
    # Supabase/pgbouncer must disable prepared statements (None, not 0).
    assert settings.db_connect_args == {"prepare_threshold": None}


@pytest.mark.parametrize(
    ("spec", "expected"),
    [("5/minute", (5, 60)), ("10/hour", (10, 3600)), ("3/second", (3, 1)), ("1/day", (1, 86400))],
)
def test_parse_rate_limit(spec: str, expected: tuple[int, int]) -> None:
    assert parse_rate_limit(spec) == expected


def test_max_upload_bytes_property() -> None:
    settings = Settings(database_url=DOCKER_URL, supabase_db_url=None, max_upload_mb=5)
    assert settings.max_upload_bytes == 5 * 1024 * 1024
