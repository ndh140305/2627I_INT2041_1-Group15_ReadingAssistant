from __future__ import annotations

import logging
from collections.abc import Callable
from datetime import datetime
from pathlib import Path
from uuid import UUID, uuid4

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.compat import UTC
from app.config import settings
from app.db import SessionLocal
from app.models import (
    Content,
    ContentType,
    Document,
    DocumentStatus,
    IngestJob,
    JobStatus,
    Paragraph,
    Sentence,
    User,
)
from app.services import difficulty, difficulty_model
from app.services.extract import extract_document
from app.services.generate import generate_batch
from app.services.segment import ParagraphSpan, segment_blocks

logger = logging.getLogger(__name__)

STAGES = ["extract", "segment", "difficulty", "generate", "ready"]


def _update_job(
    db: Session,
    job: IngestJob,
    *,
    stage: str | None = None,
    progress: int | None = None,
    status: JobStatus | None = None,
    error: str | None = None,
) -> None:
    if stage is not None:
        job.stage = stage
    if progress is not None:
        job.progress = progress
    if status is not None:
        job.status = status
    if error is not None:
        job.error = error
    db.add(job)
    db.commit()


def _document_exists(db: Session, document_id: UUID) -> bool:
    return db.scalar(select(Document.id).where(Document.id == document_id)) is not None


def _clear_derived(db: Session, document_id: UUID) -> None:
    """Delete old paragraphs (cascade removes sentences/contents) for idempotent retry."""
    paragraph_ids = db.scalars(
        select(Paragraph.id).where(Paragraph.document_id == document_id)
    ).all()
    if paragraph_ids:
        db.execute(delete(Content).where(Content.paragraph_id.in_(paragraph_ids)))
        db.execute(delete(Sentence).where(Sentence.paragraph_id.in_(paragraph_ids)))
        db.execute(delete(Paragraph).where(Paragraph.document_id == document_id))
    db.commit()


def select_paragraphs(
    paragraphs: list[ParagraphSpan],
    limit: int,
    *,
    is_prose: Callable[[str], bool] = difficulty.is_prose,
) -> tuple[list[ParagraphSpan], int]:
    """Apply the MAX_PARAGRAPHS cap without cutting body text first.

    Prose paragraphs are kept first (the earliest ones if even they exceed the
    limit); the remaining slots go to the earliest non-prose blocks (headings,
    captions, figure labels). Reading order is preserved. Returns the kept
    paragraphs and how many were dropped.
    """
    if len(paragraphs) <= limit:
        return list(paragraphs), 0
    prose = [i for i, p in enumerate(paragraphs) if is_prose(p.text)]
    keep = set(prose[:limit])
    for index in range(len(paragraphs)):
        if len(keep) >= limit:
            break
        keep.add(index)
    kept = [p for i, p in enumerate(paragraphs) if i in keep]
    return kept, len(paragraphs) - len(kept)


def run_ingest(job_id: UUID) -> None:
    """Synchronous ingest worker (runs on BackgroundTasks threadpool).

    Opens its own DB session so it never depends on the closed request session.
    """
    db = SessionLocal()
    job: IngestJob | None = None
    try:
        job = db.get(IngestJob, job_id)
        if job is None or job.status == JobStatus.cancelled:
            return
        document = db.get(Document, job.document_id)
        if document is None or document.owner_id is None:
            _update_job(db, job, status=JobStatus.failed, error="Tài liệu không tồn tại")
            return

        job.attempts = (job.attempts or 0) + 1
        job.started_at = datetime.now(UTC)
        document.status = DocumentStatus.processing
        _update_job(db, job, status=JobStatus.processing, stage="extract", progress=5)

        storage_path = document.storage_path
        if not storage_path or not Path(storage_path).exists():
            _update_job(db, job, status=JobStatus.failed, error="Không tìm thấy file PDF")
            document.status = DocumentStatus.failed
            db.commit()
            return

        # 1. extract
        extracted = extract_document(storage_path, settings.max_pages)
        if not _document_exists(db, document.id):
            _update_job(db, job, status=JobStatus.cancelled)
            return
        _update_job(db, job, stage="segment", progress=25)

        # 2. segment
        paragraphs, dropped = select_paragraphs(
            segment_blocks(extracted.blocks), settings.max_paragraphs
        )

        document.num_pages = extracted.num_pages
        document.is_single_column = extracted.is_single_column
        db.commit()

        # retry idempotency: wipe previous derived rows in own transaction
        _clear_derived(db, document.id)
        _update_job(db, job, stage="difficulty", progress=45)

        # 3. difficulty
        texts = [p.text for p in paragraphs]
        scores = difficulty_model.score_paragraphs(texts)

        # Bulk insert: assign paragraph UUIDs client-side so sentences can
        # reference them without a per-paragraph flush (avoids N round-trips).
        paragraph_rows: list[Paragraph] = []
        sentence_rows: list[Sentence] = []
        for ordinal, (span, score) in enumerate(zip(paragraphs, scores, strict=False)):
            paragraph_id = uuid4()
            paragraph_rows.append(
                Paragraph(
                    id=paragraph_id,
                    document_id=document.id,
                    ordinal=ordinal,
                    text=span.text,
                    page_no=span.page_no,
                    bbox=_bbox_dict(span),
                    char_start=span.char_start,
                    char_end=span.char_end,
                    intrinsic_score=score.get("intrinsic_score"),
                    intrinsic_level=score.get("intrinsic_level"),
                    intrinsic_confidence=score.get("intrinsic_confidence"),
                    model_used=score.get("model_used"),
                    is_prose=score.get("is_prose", True),
                )
            )
            for s_ordinal, sentence in enumerate(span.sentences):
                sentence_rows.append(
                    Sentence(
                        paragraph_id=paragraph_id,
                        ordinal=s_ordinal,
                        text=sentence.text,
                        char_start=sentence.char_start,
                        char_end=sentence.char_end,
                    )
                )
        db.add_all(paragraph_rows)
        db.add_all(sentence_rows)
        db.commit()
        _update_job(db, job, stage="generate", progress=65)

        if not _document_exists(db, document.id):
            _update_job(db, job, status=JobStatus.cancelled)
            return

        # 4. generate content for top-60 by intrinsic_score (prose only)
        user = db.get(User, job.user_id)
        top = db.scalars(
            select(Paragraph)
            .where(Paragraph.document_id == document.id, Paragraph.is_prose.is_(True))
            .order_by(Paragraph.intrinsic_score.desc().nullslast())
            .limit(settings.max_generation_paragraphs)
        ).all()
        if settings.ai_generate_in_ingest:
            generate_batch(
                db,
                list(top),
                user,
                types=[ContentType.summary, ContentType.explanation, ContentType.term],
            )
            db.commit()
        # else: content is generated lazily on demand (POST .../contents) so the
        # ingest job never blocks on slow/flaky external AI calls.

        if not _document_exists(db, document.id):
            _update_job(db, job, status=JobStatus.cancelled)
            return

        document.status = DocumentStatus.ready
        job.finished_at = datetime.now(UTC)
        warning = (
            f"Đã bỏ {dropped} đoạn vượt giới hạn {settings.max_paragraphs} "
            "(ưu tiên bỏ đoạn không phải văn xuôi)"
            if dropped
            else None
        )
        _update_job(db, job, stage="ready", progress=100, status=JobStatus.ready, error=warning)
    except Exception as exc:  # noqa: BLE001 - record failure, allow retry
        logger.exception("ingest failed for job %s", job_id)
        db.rollback()
        if job is not None:
            try:
                job = db.get(IngestJob, job_id)
                if job is not None:
                    job.status = JobStatus.failed
                    job.error = str(exc)[:1000]
                    job.finished_at = datetime.now(UTC)
                    document = db.get(Document, job.document_id)
                    if document is not None:
                        document.status = DocumentStatus.failed
                    db.commit()
            except Exception:  # noqa: BLE001
                db.rollback()
    finally:
        db.close()


def _bbox_dict(span) -> dict | None:
    bbox = getattr(span, "bbox", None)
    if bbox is None:
        return None
    result = {
        "x0": bbox[0],
        "y0": bbox[1],
        "x1": bbox[2],
        "y1": bbox[3],
        "page_no": getattr(span, "page_no", 1),
        "page_width": getattr(span, "page_width", 0.0) or None,
        "page_height": getattr(span, "page_height", 0.0) or None,
    }
    # Additive key: the top-level box is the first fragment; a paragraph that
    # continues across a page/column break lists every fragment here.
    parts = getattr(span, "parts", None) or []
    if len(parts) > 1:
        result["parts"] = [dict(part) for part in parts]
    return result


def sweep_orphan_files(db: Session, min_age_minutes: int = 60) -> int:
    """Delete stored PDFs that no longer belong to a Document row.

    Only files older than ``min_age_minutes`` are considered: a file written by an
    in-flight upload has not been committed to a Document row yet, and deleting it
    would destroy live user data. This runs at startup maintenance only.
    """
    root = Path(settings.storage_root)
    if not root.exists():
        return 0
    known = {p for p in db.scalars(select(Document.storage_path)).all() if p}
    cutoff = datetime.now(UTC).timestamp() - min_age_minutes * 60
    removed = 0
    for path in root.glob("*/*.pdf"):
        if str(path) in known:
            continue
        try:
            if path.stat().st_mtime > cutoff:
                continue
            path.unlink()
            removed += 1
        except OSError:
            logger.warning("Không xoá được file mồ côi: %s", path)
    return removed


def reap_stale_jobs(db: Session) -> int:
    """Mark jobs stuck in processing beyond the timeout as failed (startup reaper)."""
    from datetime import timedelta

    cutoff = datetime.now(UTC) - timedelta(minutes=settings.job_timeout_minutes)
    stale = db.scalars(
        select(IngestJob).where(
            IngestJob.status == JobStatus.processing, IngestJob.started_at < cutoff
        )
    ).all()
    for job in stale:
        job.status = JobStatus.failed
        job.error = "Job quá thời gian, đã đánh dấu thất bại (có thể thử lại)"
        document = db.get(Document, job.document_id)
        if document is not None and document.status == DocumentStatus.processing:
            document.status = DocumentStatus.failed
    if stale:
        db.commit()
    return len(stale)
