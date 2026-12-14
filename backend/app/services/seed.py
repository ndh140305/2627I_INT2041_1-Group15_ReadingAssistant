"""Auto-provision the demo ("seed") documents for every user.

The five PDFs in ``data/seed/`` are extracted and scored once by
``scripts/build_seed_bundle.py``; logging in then only copies the pre-computed
paragraphs into the user's library, so a fresh account has something to read
immediately instead of waiting minutes for ingestion.

The seed corpus is deliberately outside the training data (arXiv 2611.* +
PLOS ONE + OneStopEnglish); see ``data/seed/README.md``.
"""

from __future__ import annotations

import hashlib
import json
import logging
from datetime import datetime
from pathlib import Path
from typing import Any
from uuid import uuid4

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.compat import UTC
from app.config import settings
from app.models import (
    DifficultyLevel,
    Document,
    DocumentStatus,
    DocumentVisibility,
    IngestJob,
    IntrinsicConfidence,
    JobStatus,
    Paragraph,
    Sentence,
    User,
)

logger = logging.getLogger(__name__)

SEED_SOURCE_PREFIX = "seed:"
_bundle: dict[str, Any] | None = None


def _bundle_path() -> Path:
    return Path(settings.seed_dir) / "bundle.json"


def _load_bundle() -> dict[str, Any] | None:
    global _bundle
    if _bundle is not None:
        return _bundle
    path = _bundle_path()
    if not path.exists():
        logger.info("Seed bundle không có (%s) — bỏ qua tạo tài liệu mẫu", path)
        return None
    try:
        _bundle = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:  # noqa: BLE001 - demo data is optional
        logger.warning("Không đọc được seed bundle: %s", exc)
        return None
    return _bundle


def _file_digest(path: Path) -> tuple[str, int]:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest(), path.stat().st_size


def _as_level(value: str | None) -> DifficultyLevel | None:
    return DifficultyLevel(value) if value else None


def _as_confidence(value: str | None) -> IntrinsicConfidence | None:
    return IntrinsicConfidence(value) if value else None


def seed_documents(db: Session, user: User) -> int:
    """Create any missing demo documents for ``user``; return how many were added.

    Idempotent and cheap when everything already exists (one count query).
    """
    if not settings.seed_enabled:
        return 0
    bundle = _load_bundle()
    if bundle is None:
        return 0

    docs = bundle.get("docs") or []
    existing = db.scalar(
        select(func.count(Document.id)).where(
            Document.owner_id == user.id, Document.source.startswith(SEED_SOURCE_PREFIX)
        )
    )
    if (existing or 0) >= len(docs):
        return 0

    seed_dir = Path(settings.seed_dir)
    known = set(
        db.scalars(
            select(Document.source).where(
                Document.owner_id == user.id, Document.source.startswith(SEED_SOURCE_PREFIX)
            )
        ).all()
    )
    created = 0
    now = datetime.now(UTC)
    existing_digests = set(
        db.scalars(
            select(Document.sha256).where(Document.owner_id == user.id, Document.sha256.isnot(None))
        ).all()
    )
    for spec in docs:
        marker = f"{SEED_SOURCE_PREFIX}{spec['key']}"
        if marker in known:
            continue
        pdf_path = seed_dir / spec["file"]
        if not pdf_path.exists():
            logger.warning("Thiếu file seed %s", pdf_path)
            continue
        digest, size = _file_digest(pdf_path)
        if digest in existing_digests:
            logger.warning("Seed %s trùng nội dung với tài liệu đã có — bỏ qua", spec["key"])
            continue
        existing_digests.add(digest)
        document = Document(
            id=uuid4(),
            owner_id=user.id,
            title=spec["title"][:500],
            source=marker,
            license=spec.get("license"),
            sha256=digest,
            file_path=str(pdf_path.resolve()),
            storage_path=str(pdf_path.resolve()),
            original_filename=spec["file"],
            size_bytes=size,
            num_pages=spec.get("num_pages"),
            is_single_column=bool(spec.get("is_single_column", True)),
            status=DocumentStatus.ready,
            visibility=DocumentVisibility.private,
        )
        db.add(document)
        db.flush()
        db.add(
            IngestJob(
                document_id=document.id,
                user_id=user.id,
                status=JobStatus.ready,
                stage="ready",
                progress=100,
                attempts=1,
                started_at=now,
                finished_at=now,
            )
        )
        for item in spec.get("paragraphs", []):
            paragraph_id = uuid4()
            db.add(
                Paragraph(
                    id=paragraph_id,
                    document_id=document.id,
                    ordinal=item["ordinal"],
                    text=item["text"],
                    page_no=item.get("page_no", 1),
                    bbox=item.get("bbox"),
                    char_start=item.get("char_start"),
                    char_end=item.get("char_end"),
                    intrinsic_score=item.get("intrinsic_score"),
                    intrinsic_level=_as_level(item.get("intrinsic_level")),
                    intrinsic_confidence=_as_confidence(item.get("intrinsic_confidence")),
                    model_used=item.get("model_used"),
                    is_prose=bool(item.get("is_prose", True)),
                )
            )
            for ordinal, sentence in enumerate(item.get("sentences", [])):
                db.add(
                    Sentence(
                        paragraph_id=paragraph_id,
                        ordinal=ordinal,
                        text=sentence["text"],
                        char_start=sentence.get("char_start", 0),
                        char_end=sentence.get("char_end", len(sentence["text"])),
                    )
                )
        created += 1

    if created:
        db.commit()
        logger.info("Đã tạo %d tài liệu mẫu cho %s", created, user.email)
    return created
