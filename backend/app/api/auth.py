from __future__ import annotations

from datetime import datetime
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.compat import UTC
from app.config import settings
from app.core.audit import audit
from app.core.deps import get_current_user
from app.core.ratelimit import enforce
from app.core.security import (
    create_access_token,
    format_refresh_cookie,
    hash_password,
    hash_refresh_secret,
    new_refresh_secret,
    refresh_expiry,
    split_refresh_cookie,
    verify_password,
)
from app.db import get_db
from app.models import RefreshToken, User
from app.schemas.auth import (
    LoginIn,
    ProfileOut,
    ProfileUpdate,
    RegisterIn,
    TokenOut,
    UserOut,
)
from app.services.seed import seed_documents

router = APIRouter(prefix="/auth", tags=["auth"])

REFRESH_COOKIE = "refresh_token"
COOKIE_PATH = "/api/auth"


def _issue_tokens(db: Session, user: User) -> tuple[str, str, int]:
    access = create_access_token(user.id)
    secret = new_refresh_secret()
    row = RefreshToken(
        user_id=user.id,
        secret_hash=hash_refresh_secret(secret),
        expires_at=refresh_expiry(),
    )
    db.add(row)
    db.flush()
    cookie = format_refresh_cookie(row.id, secret)
    return access, cookie, settings.access_token_minutes * 60


def _set_refresh_cookie(response: Response, value: str) -> None:
    response.set_cookie(
        key=REFRESH_COOKIE,
        value=value,
        max_age=settings.refresh_token_days * 86400,
        httponly=True,
        secure=settings.cookie_secure,
        samesite="lax",
        path=COOKIE_PATH,
        domain=settings.cookie_domain,
    )


def _clear_refresh_cookie(response: Response) -> None:
    response.delete_cookie(REFRESH_COOKIE, path=COOKIE_PATH, domain=settings.cookie_domain)


@router.post("/register", response_model=TokenOut, status_code=status.HTTP_201_CREATED)
def register(payload: RegisterIn, response: Response, db: Session = Depends(get_db)) -> TokenOut:
    email = payload.email.lower()
    existing = db.scalar(select(User).where(User.email == email))
    if existing is not None:
        audit(db, "auth.register.conflict", level="warning", email=email)
        db.commit()
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email đã được đăng ký")

    user = User(
        email=email,
        password_hash=hash_password(payload.password),
        display_name=payload.display_name,
        threshold=settings.threshold_default,
    )
    db.add(user)
    try:
        db.flush()  # assigns user.id and catches the unique-email race here
        access, cookie, expires_in = _issue_tokens(db, user)
    except IntegrityError as exc:
        # A concurrent request inserted the same email between our check and flush.
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail="Email đã được đăng ký"
        ) from exc
    _set_refresh_cookie(response, cookie)
    audit(db, "auth.register.success", user_id=str(user.id))
    return TokenOut(access_token=access, expires_in=expires_in, user=UserOut.model_validate(user))


@router.post("/login", response_model=TokenOut)
def login(
    payload: LoginIn,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
) -> TokenOut:
    enforce(request, "login", settings.login_rate_limit)
    email = payload.email.lower()
    user = db.scalar(select(User).where(User.email == email))
    if user is None or not verify_password(payload.password, user.password_hash):
        audit(db, "auth.login.failed", level="warning", email=email)
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Sai email hoặc mật khẩu"
        )
    if not user.is_active:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Tài khoản đã bị khoá")

    access, cookie, expires_in = _issue_tokens(db, user)
    _set_refresh_cookie(response, cookie)
    audit(db, "auth.login.success", user_id=str(user.id))
    # Demo documents: every account gets the five curated PDFs immediately.
    seed_documents(db, user)
    return TokenOut(access_token=access, expires_in=expires_in, user=UserOut.model_validate(user))


@router.post("/refresh", response_model=TokenOut)
def refresh(
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
) -> TokenOut:
    raw = request.cookies.get(REFRESH_COOKIE)
    if not raw:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Thiếu refresh token")
    try:
        token_id, secret = split_refresh_cookie(raw)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Refresh token không hợp lệ"
        ) from exc

    row = db.get(RefreshToken, token_id)
    now = datetime.now(UTC)

    if row is None or row.secret_hash != hash_refresh_secret(secret):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Refresh token không hợp lệ"
        )

    if row.revoked_at is not None:
        # Reuse detection: a rotated/revoked token is being replayed -> revoke all.
        _revoke_all_user_tokens(db, row.user_id, now)
        audit(db, "auth.refresh.reuse_detected", level="warning", user_id=str(row.user_id))
        db.commit()
        _clear_refresh_cookie(response)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Refresh token đã bị thu hồi"
        )

    expires_at = row.expires_at
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=UTC)
    if expires_at <= now:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Refresh token đã hết hạn"
        )

    user = db.get(User, row.user_id)
    if user is None or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Tài khoản không khả dụng"
        )

    # rotate: revoke old, issue new linked via replaced_by_id
    row.revoked_at = now
    access, cookie, expires_in = _issue_tokens(db, user)
    new_id = UUID(cookie.split(".", 1)[0])
    row.replaced_by_id = new_id
    _set_refresh_cookie(response, cookie)
    audit(db, "auth.refresh.rotated", user_id=str(user.id))
    return TokenOut(access_token=access, expires_in=expires_in, user=UserOut.model_validate(user))


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(request: Request, db: Session = Depends(get_db)) -> Response:
    raw = request.cookies.get(REFRESH_COOKIE)
    if raw:
        try:
            token_id, secret = split_refresh_cookie(raw)
            row = db.get(RefreshToken, token_id)
            if row is not None and row.secret_hash == hash_refresh_secret(secret):
                row.revoked_at = datetime.now(UTC)
                audit(db, "auth.logout", user_id=str(row.user_id))
        except ValueError:
            pass
    out = Response(status_code=status.HTTP_204_NO_CONTENT)
    _clear_refresh_cookie(out)
    return out


@router.get("/me", response_model=UserOut)
def me(user: User = Depends(get_current_user)) -> UserOut:
    return UserOut.model_validate(user)


def _revoke_all_user_tokens(db: Session, user_id: UUID, now: datetime) -> None:
    rows = db.scalars(
        select(RefreshToken).where(
            RefreshToken.user_id == user_id, RefreshToken.revoked_at.is_(None)
        )
    ).all()
    for row in rows:
        row.revoked_at = now


# ---- profile ----


profile_router = APIRouter(prefix="/me", tags=["profile"])


@profile_router.get("/profile", response_model=ProfileOut)
def get_profile(user: User = Depends(get_current_user)) -> ProfileOut:
    return ProfileOut.model_validate(user)


@profile_router.patch("/profile", response_model=ProfileOut)
def update_profile(
    payload: ProfileUpdate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> ProfileOut:
    data = payload.model_dump(exclude_unset=True)
    if "display_name" in data:
        user.display_name = data["display_name"]
    if "reading_speed_wpm" in data and data["reading_speed_wpm"] is not None:
        user.reading_speed_wpm = data["reading_speed_wpm"]
    if "threshold" in data and data["threshold"] is not None:
        new_threshold = max(settings.threshold_min, min(settings.threshold_max, data["threshold"]))
        # optimistic guard against lost update within the same transaction
        current = db.scalar(select(User.threshold).where(User.id == user.id).with_for_update())
        if current is not None and current != new_threshold:
            user.threshold = new_threshold
    db.add(user)
    db.flush()
    return ProfileOut.model_validate(user)
