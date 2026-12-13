from __future__ import annotations

from sqlalchemy.orm import Session

from app.models import Log


def audit(db: Session, event: str, *, level: str = "info", **meta) -> None:
    """Persist a security/audit event. Never pass secrets into *meta*.

    Callers must only include identifiers and outcomes (e.g. user_id,
    email, reason) - never password hashes or token material.
    """
    db.add(Log(level=level, message=event, meta=meta or None))
