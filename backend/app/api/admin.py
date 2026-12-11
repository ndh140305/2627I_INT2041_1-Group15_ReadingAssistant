from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.deps import require_admin
from app.db import get_db
from app.models import IngestJob, User

router = APIRouter(prefix="/admin", tags=["admin"])


@router.get("/jobs")
def list_jobs(
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    _: User = Depends(require_admin),
) -> dict:
    total = db.scalar(select(func.count()).select_from(IngestJob)) or 0
    jobs = db.scalars(
        select(IngestJob).order_by(IngestJob.created_at.desc()).offset(offset).limit(limit)
    ).all()
    return {
        "items": [
            {
                "id": job.id,
                "document_id": job.document_id,
                "user_id": job.user_id,
                "status": job.status.value,
                "stage": job.stage,
                "progress": job.progress,
                "error": job.error,
                "attempts": job.attempts,
            }
            for job in jobs
        ],
        "total": total,
    }


@router.get("/users")
def list_users(
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    _: User = Depends(require_admin),
) -> dict:
    total = db.scalar(select(func.count()).select_from(User)) or 0
    users = db.scalars(
        select(User).order_by(User.created_at.desc()).offset(offset).limit(limit)
    ).all()
    return {
        "items": [
            {
                "id": user.id,
                "email": user.email,
                "display_name": user.display_name,
                "role": user.role.value,
                "is_active": user.is_active,
            }
            for user in users
        ],
        "total": total,
    }
