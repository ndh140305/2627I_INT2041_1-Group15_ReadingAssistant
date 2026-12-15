from __future__ import annotations

from collections.abc import Generator

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.config import settings


class Base(DeclarativeBase):
    pass


engine = create_engine(
    settings.resolved_database_url,
    pool_pre_ping=True,
    future=True,
    # connect_timeout keeps an unreachable DB (e.g. Docker off) from hanging.
    connect_args={**settings.db_connect_args, "connect_timeout": 5},
)
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


def probe_database() -> bool:
    """Return True if the configured DB answers SELECT 1 (never raises)."""
    from sqlalchemy import text

    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        return True
    except Exception:  # noqa: BLE001 - probe reports status, does not fail
        return False


def get_db() -> Generator[Session, None, None]:
    """Request-scoped session: commit on success, rollback on exception (ACID)."""
    db = SessionLocal()
    try:
        yield db
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()
