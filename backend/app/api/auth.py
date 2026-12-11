from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, Request, Response, status
from fastapi.exceptions import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import settings
from app.core.deps import get_current_user
from app.core.rate_limit import check_rate_limit
from app.core.security import (
    create_access_token,
    create_refresh_token_value,
    hash_password,
    split_refresh_token,
    verify_password,
)
from app.db import get_db
from app.models import Log, RefreshToken, User
from app.schemas.auth import LoginIn, RegisterIn, TokenOut, UserOut

router = APIRouter(prefix="/auth", tags=["auth"])


def _audit(db: Session, message: str, meta: dict | None = None) -> None:
    db.add(Log(level="info", message=message, meta=meta or {}))


def _set_refresh_cookie(response: Response, value: str) -> None:
    response.set_cookie(
        key="refresh_token",
        value=value,
        httponly=True,
        secure=settings.cookie_secure,
        samesite="lax",
        path="/api/auth",
        max_age=settings.refresh_token_days * 24 * 60 * 60,
    )


@router.post("/register", status_code=status.HTTP_201_CREATED, response_model=UserOut)
def register(payload: RegisterIn, db: Session = Depends(get_db)) -> User:
    email = str(payload.email).strip().lower()
    existing = db.scalar(select(User).where(User.email == email))
    if existing is not None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email already registered")
    user = User(
        email=email,
        password_hash=hash_password(payload.password),
        display_name=payload.display_name,
    )
    db.add(user)
    db.flush()
    _audit(db, "auth.register", {"user_id": str(user.id), "success": True})
    db.commit()
    db.refresh(user)
    return user


@router.post("/login", response_model=TokenOut)
def login(
    request: Request, payload: LoginIn, response: Response, db: Session = Depends(get_db)
) -> TokenOut:
    client_ip = request.client.host if request.client else "unknown"
    if not check_rate_limit(f"login:{client_ip}", 5, 60):
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many login attempts",
        )
    email = str(payload.email).strip().lower()
    user = db.scalar(select(User).where(User.email == email))
    if (
        user is None
        or not verify_password(payload.password, user.password_hash)
        or not user.is_active
    ):
        _audit(db, "auth.login_failed", {"email": email})
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password"
        )

    access_token = create_access_token(user.id)
    refresh_value, refresh_hash = create_refresh_token_value()
    token_id = uuid.UUID(refresh_value.split(".", 1)[0])
    db.add(
        RefreshToken(
            id=token_id,
            user_id=user.id,
            token_hash=refresh_hash,
            expires_at=datetime.now(timezone.utc) + timedelta(days=settings.refresh_token_days),
        )
    )
    _audit(db, "auth.login_success", {"user_id": str(user.id)})
    db.commit()
    _set_refresh_cookie(response, refresh_value)
    return TokenOut(access_token=access_token)


@router.post("/refresh", response_model=TokenOut)
def refresh(request: Request, response: Response, db: Session = Depends(get_db)) -> TokenOut:
    refresh_value = request.cookies.get("refresh_token")
    if not refresh_value:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Refresh token missing"
        )
    parsed = split_refresh_token(refresh_value)
    if parsed is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Refresh token invalid"
        )
    token_id_text, secret_hash = parsed
    try:
        token_id = uuid.UUID(token_id_text)
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Refresh token invalid"
        ) from None

    row = db.scalar(select(RefreshToken).where(RefreshToken.id == token_id))
    now = datetime.now(timezone.utc)
    expires_at = row.expires_at if row is not None else None
    if expires_at is not None and expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)
    reuse = (
        row is None
        or row.token_hash != secret_hash
        or row.revoked_at is not None
        or expires_at is None
        or expires_at <= now
    )
    if reuse:
        if row is not None:
            for active in db.scalars(
                select(RefreshToken).where(RefreshToken.user_id == row.user_id)
            ):
                active.revoked_at = now
            _audit(db, "auth.refresh_reuse", {"user_id": str(row.user_id), "token_id": str(row.id)})
        db.commit()
        response.delete_cookie("refresh_token", path="/api/auth")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Refresh token invalid"
        )

    user = db.scalar(select(User).where(User.id == row.user_id, User.is_active.is_(True)))
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Refresh token invalid"
        )

    row.revoked_at = now
    new_value, new_hash = create_refresh_token_value()
    new_id = uuid.UUID(new_value.split(".", 1)[0])
    db.add(
        RefreshToken(
            id=new_id,
            user_id=user.id,
            token_hash=new_hash,
            expires_at=now + timedelta(days=settings.refresh_token_days),
        )
    )
    _audit(db, "auth.refresh_rotated", {"user_id": str(user.id), "token_id": str(row.id)})
    db.commit()
    _set_refresh_cookie(response, new_value)
    return TokenOut(access_token=create_access_token(user.id))


@router.post("/logout")
def logout(request: Request, response: Response, db: Session = Depends(get_db)) -> dict[str, bool]:
    refresh_value = request.cookies.get("refresh_token")
    if refresh_value:
        parsed = split_refresh_token(refresh_value)
        if parsed is not None:
            try:
                token_id = uuid.UUID(parsed[0])
                row = db.scalar(select(RefreshToken).where(RefreshToken.id == token_id))
                if row is not None:
                    row.revoked_at = datetime.now(timezone.utc)
                    _audit(
                        db, "auth.logout", {"user_id": str(row.user_id), "token_id": str(row.id)}
                    )
            except ValueError:
                pass
    db.commit()
    response.delete_cookie("refresh_token", path="/api/auth")
    return {"ok": True}


@router.get("/me", response_model=UserOut)
def me(user: User = Depends(get_current_user)) -> User:
    return user
