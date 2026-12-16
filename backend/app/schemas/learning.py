from __future__ import annotations

from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.models import EventType, QuestionType


class SessionCreateIn(BaseModel):
    document_id: UUID
    adaptive_enabled: bool = True


class SessionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    document_id: UUID
    document_title: str | None = None
    session_no: int
    adaptive_enabled: bool
    initial_threshold: int
    started_at: datetime
    ended_at: datetime | None


# ---- events ----


class EventIn(BaseModel):
    type: EventType
    paragraph_id: UUID | None = None
    value: dict[str, Any] = Field(default_factory=dict)
    occurred_at: datetime | None = None

    @model_validator(mode="after")
    def _validate_payload(self) -> EventIn:
        EventPayload.validate(self.type, self.value, self.paragraph_id)
        return self


class EventBatchIn(BaseModel):
    events: list[EventIn] = Field(min_length=1, max_length=200)


class EventBatchOut(BaseModel):
    accepted: int


class EventPayload:
    """Validates `value` payloads per docs/CONTRACTS/events.md (atomic, D-08)."""

    REQUIRED_PARAGRAPH = {
        EventType.visibility,
        EventType.selection,
        EventType.repeat_read,
        EventType.dwell,
        EventType.abandon,
    }

    @staticmethod
    def _ratio(value: Any, field: str) -> None:
        if not isinstance(value, (int, float)) or isinstance(value, bool):
            raise ValueError(f"{field} phải là số")
        if not 0.0 <= float(value) <= 1.0:
            raise ValueError(f"{field} phải trong khoảng 0..1")

    @staticmethod
    def _int(value: Any, field: str, min_value: int | None = None) -> None:
        if not isinstance(value, int) or isinstance(value, bool):
            raise ValueError(f"{field} phải là số nguyên")
        if min_value is not None and value < min_value:
            raise ValueError(f"{field} phải >= {min_value}")

    @staticmethod
    def _number(value: Any, field: str) -> None:
        if not isinstance(value, (int, float)) or isinstance(value, bool):
            raise ValueError(f"{field} phải là số")

    @classmethod
    def validate(
        cls, event_type: EventType, value: dict[str, Any], paragraph_id: UUID | None
    ) -> None:
        if event_type in cls.REQUIRED_PARAGRAPH and paragraph_id is None:
            raise ValueError(f"event '{event_type.value}' cần paragraph_id")

        v = value
        if event_type == EventType.scroll:
            cls._ratio(v.get("scroll_pct"), "scroll_pct")
            cls._ratio(v.get("viewport_pct"), "viewport_pct")
        elif event_type == EventType.visibility:
            if not isinstance(v.get("visible"), bool):
                raise ValueError("visibility.visible phải là bool")
            cls._ratio(v.get("ratio"), "ratio")
        elif event_type in (
            EventType.focus,
            EventType.blur,
            EventType.tab_visible,
            EventType.tab_hidden,
        ):
            pass
        elif event_type == EventType.selection:
            if not isinstance(v.get("text"), str) or not v.get("text"):
                raise ValueError("selection.text phải là chuỗi không rỗng")
            cls._int(v.get("char_start"), "char_start")
            cls._int(v.get("char_end"), "char_end")
        elif event_type == EventType.repeat_read:
            cls._int(v.get("sentence_ordinal"), "sentence_ordinal")
            cls._int(v.get("count"), "count", min_value=1)
        elif event_type == EventType.font_resize:
            cls._int(v.get("font_px"), "font_px", min_value=1)
        elif event_type == EventType.zoom:
            cls._number(v.get("zoom"), "zoom")
        elif event_type == EventType.dwell:
            cls._int(v.get("dwell_ms"), "dwell_ms", min_value=0)
            cls._int(v.get("baseline_ms"), "baseline_ms", min_value=0)
            cls._number(v.get("ratio"), "ratio")
        elif event_type == EventType.abandon:
            cls._ratio(v.get("progress_pct"), "progress_pct")


# ---- contents / suggestion ----


class CitationOut(BaseModel):
    sentence_id: UUID | None = None
    char_start: int
    char_end: int
    quote: str


class ContentOut(BaseModel):
    id: UUID
    paragraph_id: UUID
    type: str
    target: str | None = None
    content: str
    citations: list[CitationOut] = Field(default_factory=list)
    is_valid: bool


class SentenceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    ordinal: int
    text: str
    char_start: int
    char_end: int


class ParagraphDetailOut(BaseModel):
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
    sentences: list[SentenceOut]
    contents: list[ContentOut]


# ---- suggestions / feedback ----


class SuggestionCreateIn(BaseModel):
    session_id: UUID
    paragraph_id: UUID
    type: str = Field(pattern="^(summary|explanation|term|quiz)$")


class SuggestionOut(BaseModel):
    id: UUID
    session_id: UUID
    paragraph_id: UUID
    type: str
    content: str
    citation: str | None
    is_valid: bool
    feedback: str | None


class FeedbackIn(BaseModel):
    feedback: str = Field(pattern="^(helpful|not_helpful|skipped)$")


# ---- quizzes ----


class QuizCreateIn(BaseModel):
    session_id: UUID
    paragraph_id: UUID
    round_no: int = Field(ge=1, le=2)


class QuizAnswerIn(BaseModel):
    answer: Any


class QuizOut(BaseModel):
    id: UUID
    session_id: UUID
    paragraph_id: UUID
    round_no: int
    question_type: QuestionType
    question: str
    options: dict | None
    source_sentence: str | None
    is_correct: bool | None
    answer: Any = None


class QuizAnswerOut(BaseModel):
    quiz_id: UUID
    is_correct: bool
    partial: float = 0.0
    correct_answer: Any
    source_sentence: str | None
    next_round: int | None = None
    done: bool


# ---- dashboard ----


class DashboardOut(BaseModel):
    session_id: UUID
    paragraphs_read: int
    quiz_accuracy: float | None
    terms_looked_up: int
    paragraphs_not_mastered: int
    empty: bool
    total_paragraphs: int


class SessionParagraphOut(BaseModel):
    id: UUID
    ordinal: int
    page_no: int
    intrinsic_level: str | None = None
    intrinsic_score: float | None = None
    text_snippet: str


class SessionQuizOut(BaseModel):
    id: UUID
    paragraph_id: UUID
    paragraph_ordinal: int
    round_no: int
    question_type: str
    question: str
    source_sentence: str | None = None
    is_correct: bool | None = None
    partial_score: float | None = None


class SessionTermOut(BaseModel):
    paragraph_id: UUID
    paragraph_ordinal: int
    content: str
    created_at: datetime


class SessionDetailOut(BaseModel):
    id: UUID
    document_id: UUID
    document_title: str | None = None
    session_no: int
    adaptive_enabled: bool
    initial_threshold: int
    started_at: datetime
    ended_at: datetime | None = None
    paragraphs_read: int
    total_paragraphs: int
    quiz_accuracy: float | None = None
    terms_looked_up: int
    paragraphs_not_mastered: int
    paragraphs: list[SessionParagraphOut] = Field(default_factory=list)
    quizzes: list[SessionQuizOut] = Field(default_factory=list)
    terms: list[SessionTermOut] = Field(default_factory=list)
