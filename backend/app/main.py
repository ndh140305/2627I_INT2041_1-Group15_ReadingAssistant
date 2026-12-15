from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.admin import router as admin_router
from app.api.auth import profile_router
from app.api.auth import router as auth_router
from app.api.documents import router as documents_router
from app.api.health import router as health_router
from app.api.learning import router as learning_router
from app.config import settings
from app.db import SessionLocal
from app.services.ingest import reap_stale_jobs

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    # startup reaper: mark jobs stuck in processing as failed so they can be retried
    try:
        db = SessionLocal()
        try:
            reaped = reap_stale_jobs(db)
            if reaped:
                logger.warning("Reaped %d stale ingest jobs", reaped)
        finally:
            db.close()
    except Exception:  # noqa: BLE001 - don't block startup if DB is unavailable
        logger.exception("startup reaper failed")

    # No Supabase URI => rely on Docker Postgres. Warn (do not block) if it is off.
    if not settings.is_supabase:
        from app.db import probe_database

        if probe_database():
            logger.info("Database reachable.")
        else:
            logger.warning(
                "No reachable database and SUPABASE_DB_URL is empty. "
                "Start Docker Postgres (`docker compose up -d db`), run the embedded "
                "`python scripts/dev_serve.py`, or set SUPABASE_DB_URL. "
                "The app will keep running; DB-backed requests will fail until a DB is available."
            )
    else:
        logger.info("Database backend: Supabase.")
    yield


app = FastAPI(title="Reading Assistant API", version="0.2.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(health_router, prefix="/api")
app.include_router(auth_router, prefix="/api")
app.include_router(profile_router, prefix="/api")
app.include_router(documents_router, prefix="/api")
app.include_router(learning_router, prefix="/api")
app.include_router(admin_router, prefix="/api")


@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    logger.exception("Unhandled error on %s", request.url.path)
    return JSONResponse(status_code=500, content={"detail": "Lỗi máy chủ nội bộ"})


@app.get("/")
def root() -> dict[str, str]:
    return {"name": "Reading Assistant API", "docs": "/docs"}
