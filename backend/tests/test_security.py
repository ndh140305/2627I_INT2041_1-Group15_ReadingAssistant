"""Unit tests for app.core.security (password hashing + JWT + refresh cookie)."""

from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone

import jwt
import pytest

from app.config import settings
from app.core import security


def test_password_hash_roundtrip() -> None:
    hashed = security.hash_password("s3cret-password")
    assert hashed != "s3cret-password"
    assert security.verify_password("s3cret-password", hashed) is True


def test_verify_password_rejects_wrong() -> None:
    hashed = security.hash_password("correct-horse")
    assert security.verify_password("wrong", hashed) is False


def test_verify_password_malformed_hash_fails_closed() -> None:
    assert security.verify_password("anything", "not-a-valid-hash") is False


def test_access_token_roundtrip() -> None:
    user_id = uuid.uuid4()
    token = security.create_access_token(user_id)
    payload = security.decode_access_token(token)
    assert payload["sub"] == str(user_id)
    assert payload["type"] == "access"


def test_decode_rejects_expired_token() -> None:
    # Mint a token whose expiry is already in the past.
    past = datetime.now(timezone.utc) - timedelta(minutes=settings.access_token_minutes + 5)
    expired = jwt.encode(
        {"sub": str(uuid.uuid4()), "iam": 1, "exp": int(past.timestamp()), "type": "access"},
        settings.jwt_secret,
        algorithm=settings.jwt_algorithm,
    )
    with pytest.raises(ValueError):
        security.decode_access_token(expired)


def test_decode_rejects_wrong_token_type() -> None:
    payload = {
        "sub": str(uuid.uuid4()),
        "exp": int((datetime.now(timezone.utc) + timedelta(minutes=5)).timestamp()),
        "type": "refresh",
    }
    token = jwt.encode(payload, settings.jwt_secret, algorithm=settings.jwt_algorithm)
    with pytest.raises(ValueError):
        security.decode_access_token(token)


def test_decode_rejects_garbage() -> None:
    with pytest.raises(ValueError):
        security.decode_access_token("not.a.jwt")


def test_refresh_secret_is_random() -> None:
    assert security.new_refresh_secret() != security.new_refresh_secret()


def test_hash_refresh_secret_is_stable() -> None:
    secret = security.new_refresh_secret()
    assert security.hash_refresh_secret(secret) == security.hash_refresh_secret(secret)


def test_refresh_cookie_format_and_split_roundtrip() -> None:
    token_id = uuid.uuid4()
    secret = security.new_refresh_secret()
    raw = security.format_refresh_cookie(token_id, secret)
    parsed_id, parsed_secret = security.split_refresh_cookie(raw)
    assert parsed_id == token_id
    assert parsed_secret == secret


def test_split_refresh_cookie_rejects_missing_secret() -> None:
    with pytest.raises(ValueError):
        security.split_refresh_cookie(str(uuid.uuid4()))


def test_refresh_expiry_is_in_future() -> None:
    expiry = security.refresh_expiry()
    assert expiry > datetime.now(timezone.utc)
