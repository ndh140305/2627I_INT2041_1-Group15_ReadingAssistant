from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.deps import require_admin
from app.db import get_db
from app.models import IngestJob, User
from app.schemas.documents import AdminJobOut, AdminUserOut

router = APIRouter(prefix="/admin", tags=["admin"])


@router.get("/jobs")
def list_jobs(
    limit: int = 50,
    offset: int = 0,
    db: Session = Depends(get_db),
    _admin: User = Depends(require_admin),
) -> dict:
    limit = max(1, min(200, limit))
    total = db.scalar(select(func.count(IngestJob.id))) or 0
    rows = db.scalars(
        select(IngestJob).order_by(IngestJob.created_at.desc()).limit(limit).offset(max(0, offset))
    ).all()
    return {
        "items": [AdminJobOut.model_validate(j).model_dump(mode="json") for j in rows],
        "total": total,
    }


@router.get("/users")
def list_users(
    limit: int = 50,
    offset: int = 0,
    db: Session = Depends(get_db),
    _admin: User = Depends(require_admin),
) -> dict:
    limit = max(1, min(200, limit))
    total = db.scalar(select(func.count(User.id))) or 0
    rows = db.scalars(
        select(User).order_by(User.created_at.desc()).limit(limit).offset(max(0, offset))
    ).all()
    return {
        "items": [AdminUserOut.model_validate(u).model_dump(mode="json") for u in rows],
        "total": total,
    }
