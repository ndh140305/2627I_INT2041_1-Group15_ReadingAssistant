from __future__ import annotations

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict


class DocumentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    title: str
    original_filename: str | None
    num_pages: int | None
    status: str
    visibility: str
    size_bytes: int | None
    created_at: datetime


class DocumentListOut(BaseModel):
    items: list[DocumentOut]
    total: int


class UploadOut(BaseModel):
    document_id: UUID
    job_id: UUID | None
    deduplicated: bool = False


class JobStatusOut(BaseModel):
    document_id: UUID
    job_id: UUID | None
    status: str
    stage: str | None
    progress: int
    error: str | None
    attempts: int


class ParagraphOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    ordinal: int
    page_no: int
    bbox: dict | None
    text: str
    char_start: int | None
    char_end: int | None
    intrinsic_score: float | None
    intrinsic_level: str | None
    intrinsic_confidence: str | None
    model_used: str | None
    is_prose: bool


class ParagraphListOut(BaseModel):
    items: list[ParagraphOut]
    total: int


class AdminJobOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    document_id: UUID
    user_id: UUID
    status: str
    stage: str | None
    progress: int
    attempts: int
    created_at: datetime


class AdminUserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    email: str
    display_name: str | None
    role: str
    is_active: bool
    created_at: datetime
