import hashlib
import uuid
from pathlib import Path

import fitz
from fastapi import (
    APIRouter,
    Depends,
    File,
    Form,
    HTTPException,
    Query,
    Request,
    UploadFile,
    status,
)
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config import settings
from app.core.deps import get_current_user
from app.core.rate_limit import check_rate_limit
from app.db import get_db
from app.models import Document, DocumentStatus, IngestJob, JobStatus, Paragraph, User
from app.schemas.documents import (
    DocumentListOut,
    DocumentOut,
    DocumentUploadOut,
    JobStatusOut,
    ParagraphOut,
)

router = APIRouter(prefix="/documents", tags=["documents"])


def _validate_pdf_bytes(content: bytes) -> tuple[int, str | None]:
    if not content.startswith(b"%PDF-"):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="File is not a PDF"
        )
    try:
        pdf = fitz.open(stream=content, filetype="pdf")
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Invalid PDF"
        ) from exc
    try:
        if pdf.is_encrypted:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Encrypted PDF is not allowed",
            )
        if pdf.page_count > settings.max_pages:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="PDF exceeds the page limit",
            )
        if pdf.page_count == 0:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="PDF has no pages"
            )
        text = "".join(page.get_text("text") for page in pdf)
        if not text.strip():
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="PDF has no text layer"
            )
        return pdf.page_count, None
    finally:
        pdf.close()


@router.post("", response_model=DocumentUploadOut)
async def upload_document(
    request: Request,
    file: UploadFile = File(...),
    title: str | None = Form(default=None),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> DocumentUploadOut:
    authorization = request.headers.get("authorization", "anonymous")
    if not check_rate_limit(f"upload:{authorization}", 10, 3600):
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many upload attempts",
        )
    content = await file.read()
    size_mb = len(content) / (1024 * 1024)
    if size_mb > settings.max_upload_mb:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail="File exceeds the upload limit",
        )
    num_pages, _ = _validate_pdf_bytes(content)

    sha256 = hashlib.sha256(content).hexdigest()
    existing = db.scalar(
        select(Document).where(Document.owner_id == user.id, Document.sha256 == sha256)
    )
    if existing is not None:
        job = db.scalar(
            select(IngestJob)
            .where(IngestJob.document_id == existing.id)
            .order_by(IngestJob.created_at.desc())
        )
        if job is None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT, detail="Duplicate document has no ingest job"
            )
        return DocumentUploadOut(document_id=existing.id, job_id=job.id)

    document_id = uuid.uuid4()
    filename = file.filename or "document.pdf"
    storage_dir = Path(settings.storage_root) / str(user.id)
    storage_dir.mkdir(parents=True, exist_ok=True)
    storage_path = storage_dir / f"{document_id}.pdf"
    with storage_path.open("wb") as target:
        target.write(content)

    document = Document(
        id=document_id,
        owner_id=user.id,
        title=(title or filename).strip()[:500],
        original_filename=filename[:255],
        storage_path=str(storage_path),
        size_bytes=len(content),
        sha256=sha256,
        num_pages=num_pages,
        status=DocumentStatus.pending,
    )
    db.add(document)
    db.flush()
    job = IngestJob(
        document_id=document.id,
        user_id=user.id,
        status=JobStatus.queued,
        stage="queued",
        progress=0,
    )
    db.add(job)
    db.commit()
    db.refresh(job)
    return DocumentUploadOut(document_id=document.id, job_id=job.id)


@router.get("", response_model=DocumentListOut)
def list_documents(
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> DocumentListOut:
    visible = (Document.owner_id == user.id) | (Document.visibility == "public")
    total = db.scalar(select(func.count()).select_from(Document).where(visible)) or 0
    rows = db.scalars(
        select(Document)
        .where(visible)
        .order_by(Document.created_at.desc())
        .offset(offset)
        .limit(limit)
    ).all()
    return DocumentListOut(items=[DocumentOut.model_validate(row) for row in rows], total=total)


@router.get("/{document_id}", response_model=DocumentOut)
def get_document(
    document_id: uuid.UUID, db: Session = Depends(get_db), user: User = Depends(get_current_user)
) -> Document:
    document = db.scalar(
        select(Document).where(
            Document.id == document_id,
            (Document.owner_id == user.id) | (Document.visibility == "public"),
        )
    )
    if document is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found")
    return document


@router.delete("/{document_id}", status_code=status.HTTP_200_OK)
def delete_document(
    document_id: uuid.UUID, db: Session = Depends(get_db), user: User = Depends(get_current_user)
) -> dict[str, bool]:
    document = db.scalar(
        select(Document).where(Document.id == document_id, Document.owner_id == user.id)
    )
    if document is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found")
    if document.storage_path:
        Path(document.storage_path).unlink(missing_ok=True)
    db.delete(document)
    db.commit()
    return {"ok": True}


@router.get("/{document_id}/status", response_model=JobStatusOut)
def document_status(
    document_id: uuid.UUID, db: Session = Depends(get_db), user: User = Depends(get_current_user)
) -> JobStatusOut:
    document = db.scalar(
        select(Document).where(
            Document.id == document_id,
            (Document.owner_id == user.id) | (Document.visibility == "public"),
        )
    )
    if document is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found")
    job = db.scalar(
        select(IngestJob)
        .where(IngestJob.document_id == document.id)
        .order_by(IngestJob.created_at.desc())
    )
    if job is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Ingest job not found")
    return JobStatusOut.model_validate(job)


@router.get("/{document_id}/paragraphs", response_model=list[ParagraphOut])
def document_paragraphs(
    document_id: uuid.UUID, db: Session = Depends(get_db), user: User = Depends(get_current_user)
) -> list[ParagraphOut]:
    document = db.scalar(
        select(Document).where(
            Document.id == document_id,
            (Document.owner_id == user.id) | (Document.visibility == "public"),
        )
    )
    if document is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found")
    paragraphs = db.scalars(
        select(Paragraph).where(Paragraph.document_id == document.id).order_by(Paragraph.ordinal)
    ).all()
    return [ParagraphOut.model_validate(paragraph) for paragraph in paragraphs]
