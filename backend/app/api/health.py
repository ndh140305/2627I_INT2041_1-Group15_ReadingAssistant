from fastapi import APIRouter

from app.config import settings
from app.db import probe_database
from app.services.difficulty import difficulty_backend

router = APIRouter(tags=["health"])


@router.get("/health")
def health() -> dict:
    return {
        "status": "ok",
        "difficulty_backend": difficulty_backend(),
        "db_backend": "supabase" if settings.is_supabase else "postgres",
        "db_reachable": probe_database(),
    }
