from __future__ import annotations

import hashlib
import logging
import re
import uuid
from pathlib import Path

from fastapi import (
    APIRouter,
    BackgroundTasks,
    Depends,
    File,
    Form,
    HTTPException,
    Request,
    Response,
    UploadFile,
    status,
)
from fastapi.responses import FileResponse
from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from starlette.concurrency import run_in_threadpool

from app.config import settings
from app.core.deps import get_current_user, get_owned_document, get_owner_only_document
from app.core.ratelimit import enforce
from app.db import get_db
from app.models import (
    Document,
    DocumentStatus,
    DocumentVisibility,
    IngestJob,
    JobStatus,
    Paragraph,
    User,
)
from app.schemas.documents import (
    DocumentListOut,
    DocumentOut,
    JobStatusOut,
    ParagraphListOut,
    ParagraphOut,
    UploadOut,
)
from app.services.extract import PdfValidationError, inspect_pdf
from app.services.ingest import run_ingest
from app.services.seed import seed_documents

router = APIRouter(prefix="/documents", tags=["documents"])

logger = logging.getLogger(__name__)

_UNSAFE = re.compile(r"[^A-Za-z0-9._-]+")


def _stream_to_file(file: UploadFile, destination: Path, max_bytes: int) -> int:
    """Write the upload to disk in chunks; raise 413 as soon as it exceeds the cap."""
    written = 0
    destination.parent.mkdir(parents=True, exist_ok=True)
    try:
        with destination.open("wb") as out:
            while True:
                chunk = file.file.read(1024 * 1024)
                if not chunk:
                    break
                written += len(chunk)
                if written > max_bytes:
                    raise HTTPException(
                        status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                        detail=f"File vượt quá {max_bytes // (1024 * 1024)}MB",
                    )
                out.write(chunk)
    except Exception:
        destination.unlink(missing_ok=True)
        raise
    return written


@router.post("", response_model=UploadOut, status_code=status.HTTP_201_CREATED)
async def upload_document(
    request: Request,
    background: BackgroundTasks,
    file: UploadFile = File(...),
    title: str | None = Form(default=None),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> UploadOut:
    enforce(request, "upload", settings.upload_rate_limit, subject=str(user.id))

    declared = request.headers.get("content-length")
    if declared is not None:
        try:
            if int(declared) > settings.max_upload_bytes + 1024 * 1024:
                raise HTTPException(
                    status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                    detail=f"File vượt quá {settings.max_upload_mb}MB",
                )
        except ValueError:
            pass

    settings.ensure_storage()
    user_dir = Path(settings.storage_root) / str(user.id)
    document_id = uuid.uuid4()
    storage_path = user_dir / f"{document_id}.pdf"
    size_bytes = await run_in_threadpool(
        _stream_to_file, file, storage_path, settings.max_upload_bytes
    )
    if size_bytes == 0:
        storage_path.unlink(missing_ok=True)
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="File rỗng")
    with storage_path.open("rb") as check:
        magic = check.read(5)
    if not magic.startswith(b"%PDF-"):
        storage_path.unlink(missing_ok=True)
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="File không phải PDF hợp lệ",
        )

    sha256 = hashlib.sha256()
    with storage_path.open("rb") as source:
        for block in iter(lambda: source.read(1024 * 1024), b""):
            sha256.update(block)
    digest = sha256.hexdigest()

    existing = db.scalar(
        select(Document).where(Document.owner_id == user.id, Document.sha256 == digest)
    )
    if existing is not None:
        storage_path.unlink(missing_ok=True)
        job = db.scalar(
            select(IngestJob)
            .where(IngestJob.document_id == existing.id)
            .order_by(IngestJob.created_at.desc())
        )
        return UploadOut(
            document_id=existing.id,
            job_id=job.id if job is not None else None,
            deduplicated=True,
        )

    # synchronous validation (D-07) off the event loop: reject scan/encrypted/too-many-pages
    try:
        meta = await run_in_threadpool(inspect_pdf, storage_path)
    except PdfValidationError as exc:
        storage_path.unlink(missing_ok=True)
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)
        ) from exc
    if meta["num_pages"] > settings.max_pages:
        storage_path.unlink(missing_ok=True)
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"PDF vượt quá {settings.max_pages} trang",
        )

    safe_name = _UNSAFE.sub("_", file.filename or "document.pdf")[:200]
    document = Document(
        id=document_id,
        owner_id=user.id,
        title=(title or file.filename or "Tài liệu").strip()[:500],
        original_filename=safe_name,
        sha256=digest,
        size_bytes=size_bytes,
        storage_path=str(storage_path),
        file_path=str(storage_path),
        num_pages=meta["num_pages"],
        status=DocumentStatus.pending,
        visibility=DocumentVisibility.private,
    )
    try:
        db.add(document)
        db.flush()
    except IntegrityError:
        # A concurrent identical upload committed first (uq_documents_owner_sha256).
        db.rollback()
        storage_path.unlink(missing_ok=True)
        existing = db.scalar(
            select(Document).where(Document.owner_id == user.id, Document.sha256 == digest)
        )
        if existing is None:
            raise
        job = db.scalar(
            select(IngestJob)
            .where(IngestJob.document_id == existing.id)
            .order_by(IngestJob.created_at.desc())
        )
        return UploadOut(
            document_id=existing.id,
            job_id=job.id if job is not None else None,
            deduplicated=True,
        )

    job = IngestJob(document_id=document.id, user_id=user.id, status=JobStatus.queued)
    db.add(job)
    db.flush()
    job_id = job.id
    db.commit()

    background.add_task(run_ingest, job_id)
    return UploadOut(document_id=document.id, job_id=job_id, deduplicated=False)


@router.get("", response_model=DocumentListOut)
def list_documents(
    limit: int = 20,
    offset: int = 0,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> DocumentListOut:
    # Opening the library is enough to provision the demo documents, so accounts
    # created before the seed bundle existed also get them.
    seed_documents(db, user)
    limit = max(1, min(100, limit))
    condition = or_(Document.owner_id == user.id, Document.visibility == DocumentVisibility.public)
    total = db.scalar(select(func.count(Document.id)).where(condition)) or 0
    rows = db.scalars(
        select(Document)
        .where(condition)
        .order_by(Document.created_at.desc())
        .limit(limit)
        .offset(max(0, offset))
    ).all()
    return DocumentListOut(items=[DocumentOut.model_validate(d) for d in rows], total=total)


@router.get("/{document_id}", response_model=DocumentOut)
def get_document(document: Document = Depends(get_owned_document)) -> DocumentOut:
    return DocumentOut.model_validate(document)


@router.delete("/{document_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_document(
    document: Document = Depends(get_owner_only_document),
    db: Session = Depends(get_db),
) -> Response:
    jobs = db.scalars(
        select(IngestJob).where(
            IngestJob.document_id == document.id,
            IngestJob.status.in_([JobStatus.queued, JobStatus.processing]),
        )
    ).all()
    for job in jobs:
        job.status = JobStatus.cancelled
    storage_path = document.storage_path
    db.delete(document)
    db.commit()
    # Seed PDFs are shared between users; never unlink them from a user's delete.
    if storage_path and not _is_seed_path(storage_path):
        try:
            Path(storage_path).unlink(missing_ok=True)
        except OSError:
            # The ingest worker may still hold the file on Windows; the orphan
            # sweeper removes it once the handle is released.
            logger.warning("Không xoá được file PDF (sẽ dọn sau): %s", storage_path)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


def _is_seed_path(storage_path: str) -> bool:
    """True when the file belongs to the shared demo corpus (data/seed)."""
    try:
        Path(storage_path).resolve().relative_to(Path(settings.seed_dir).resolve())
    except (OSError, ValueError):
        return False
    return True


@router.get("/{document_id}/status", response_model=JobStatusOut)
def job_status(
    document: Document = Depends(get_owned_document),
    db: Session = Depends(get_db),
) -> JobStatusOut:
    job = db.scalar(
        select(IngestJob)
        .where(IngestJob.document_id == document.id)
        .order_by(IngestJob.created_at.desc())
    )
    if job is None:
        return JobStatusOut(
            document_id=document.id,
            job_id=None,
            status=document.status.value,
            stage=None,
            progress=100 if document.status == DocumentStatus.ready else 0,
            error=None,
            attempts=0,
        )
    return JobStatusOut(
        document_id=document.id,
        job_id=job.id,
        status=job.status.value,
        stage=job.stage,
        progress=job.progress,
        error=job.error,
        attempts=job.attempts,
    )


@router.post("/{document_id}/retry", response_model=JobStatusOut)
def retry_document(
    background: BackgroundTasks,
    document: Document = Depends(get_owner_only_document),
    db: Session = Depends(get_db),
) -> JobStatusOut:
    # Row lock: two concurrent retry requests cannot both re-queue the job.
    job = db.scalar(
        select(IngestJob)
        .where(IngestJob.document_id == document.id)
        .order_by(IngestJob.created_at.desc())
        .with_for_update()
    )
    if job is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Không có job để thử lại")
    if job.status in (JobStatus.queued, JobStatus.processing):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail="Job đang chạy, không thể thử lại"
        )
    if job.status != JobStatus.failed:
        # Retry rebuilds every paragraph; on a ready document that would
        # cascade-delete the reader's contents/quizzes for nothing.
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail="Chỉ thử lại được job đã thất bại"
        )
    job.status = JobStatus.queued
    job.stage = None
    job.progress = 0
    job.error = None
    document.status = DocumentStatus.pending
    db.add_all([job, document])
    db.commit()
    background.add_task(run_ingest, job.id)
    return JobStatusOut(
        document_id=document.id,
        job_id=job.id,
        status=job.status.value,
        stage=job.stage,
        progress=job.progress,
        error=job.error,
        attempts=job.attempts,
    )


@router.get("/{document_id}/paragraphs", response_model=ParagraphListOut)
def list_paragraphs(
    limit: int = 50,
    offset: int = 0,
    document: Document = Depends(get_owned_document),
    db: Session = Depends(get_db),
) -> ParagraphListOut:
    limit = max(1, min(200, limit))
    total = (
        db.scalar(select(func.count(Paragraph.id)).where(Paragraph.document_id == document.id)) or 0
    )
    rows = db.scalars(
        select(Paragraph)
        .where(Paragraph.document_id == document.id)
        .order_by(Paragraph.ordinal)
        .limit(limit)
        .offset(max(0, offset))
    ).all()
    return ParagraphListOut(items=[ParagraphOut.model_validate(p) for p in rows], total=total)


@router.get("/{document_id}/file")
def download_pdf(document: Document = Depends(get_owned_document)) -> FileResponse:
    path = document.storage_path or document.file_path
    if not path or not Path(path).exists():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Không tìm thấy file")
    return FileResponse(
        path,
        media_type="application/pdf",
        filename=document.original_filename or f"{document.id}.pdf",
        content_disposition_type="inline",
    )
