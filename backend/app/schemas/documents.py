from datetime import datetime
from uuid import UUID

from pydantic import BaseModel


class DocumentOut(BaseModel):
    id: UUID
    title: str
    original_filename: str | None
    num_pages: int | None
    size_bytes: int | None
    visibility: str
    status: str
    sha256: str | None
    created_at: datetime

    model_config = {"from_attributes": True}


class DocumentUploadOut(BaseModel):
    document_id: UUID
    job_id: UUID


class DocumentListOut(BaseModel):
    items: list[DocumentOut]
    total: int


class JobStatusOut(BaseModel):
    id: UUID
    status: str
    stage: str | None
    progress: int
    error: str | None
    attempts: int

    model_config = {"from_attributes": True}


class ParagraphOut(BaseModel):
    id: UUID
    ordinal: int
    page_no: int
    text: str
    intrinsic_score: float | None
    intrinsic_level: str | None

    model_config = {"from_attributes": True}
