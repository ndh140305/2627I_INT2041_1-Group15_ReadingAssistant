from __future__ import annotations

import hashlib
import secrets
import uuid
from datetime import datetime, timedelta, timezone

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError

from app.config import settings

password_hasher = PasswordHasher()


def hash_password(password: str) -> str:
    return password_hasher.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return password_hasher.verify(password_hash, password)
    except VerifyMismatchError:
        return False


def create_access_token(user_id: uuid.UUID) -> str:
    now = datetime.now(timezone.utc)
    payload = {
        "sub": str(user_id),
        "type": "access",
        "iat": now,
        "exp": now + timedelta(minutes=settings.access_token_minutes),
    }
    return jwt.encode(payload, settings.jwt_secret, algorithm="HS256")


def verify_access_token(token: str) -> uuid.UUID:
    payload = jwt.decode(token, settings.jwt_secret, algorithms=["HS256"])
    if payload.get("type") != "access":
        raise jwt.InvalidTokenError("Invalid access token type")
    return uuid.UUID(str(payload["sub"]))


def create_refresh_token_value() -> tuple[str, str]:
    token_id = str(uuid.uuid4())
    secret = secrets.token_urlsafe(48)
    return f"{token_id}.{secret}", hashlib.sha256(secret.encode("utf-8")).hexdigest()


def split_refresh_token(value: str) -> tuple[str, str] | None:
    token_id, separator, secret = value.partition(".")
    if not separator or not token_id or not secret:
        return None
    return token_id, hashlib.sha256(secret.encode("utf-8")).hexdigest()
