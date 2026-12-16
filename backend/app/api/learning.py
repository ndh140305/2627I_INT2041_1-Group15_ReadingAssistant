from __future__ import annotations

from datetime import datetime
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.compat import UTC
from app.core.deps import get_current_user, get_owned_session
from app.db import get_db
from app.models import (
    Content,
    ContentType,
    Document,
    Event,
    Paragraph,
    ReadingSession,
    Suggestion,
    SuggestionType,
    User,
)
from app.schemas.learning import (
    ContentOut,
    DashboardOut,
    EventBatchIn,
    EventBatchOut,
    FeedbackIn,
    ParagraphDetailOut,
    QuizAnswerIn,
    QuizAnswerOut,
    QuizCreateIn,
    QuizOut,
    SentenceOut,
    SessionCreateIn,
    SessionDetailOut,
    SessionOut,
    SuggestionCreateIn,
    SuggestionOut,
)
from app.services import quiz as quiz_service
from app.services.dashboard import session_dashboard, session_detail
from app.services.generate import generate_content

router = APIRouter(tags=["learning"])


# ---------------- helpers ----------------


def _paragraph_for_user(db: Session, paragraph_id: UUID, user: User) -> Paragraph:
    paragraph = db.get(Paragraph, paragraph_id)
    if paragraph is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Không tìm thấy đoạn")
    document = db.get(Document, paragraph.document_id)
    if document is None or (document.owner_id != user.id and document.visibility != "public"):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Không tìm thấy đoạn")
    return paragraph


def _content_out(content: Content) -> ContentOut:
    payload = content.payload or {}
    citations = []
    for c in content.citations or []:
        citations.append(
            {
                "sentence_id": c.get("sentence_id"),
                "char_start": c.get("char_start", 0),
                "char_end": c.get("char_end", 0),
                "quote": c.get("quote", ""),
            }
        )
    return ContentOut(
        id=content.id,
        paragraph_id=content.paragraph_id,
        type=content.type.value,
        target=payload.get("target"),
        content=payload.get("content", ""),
        citations=citations,
        is_valid=content.is_valid,
    )


# ---------------- sessions ----------------


@router.post("/sessions", response_model=SessionOut, status_code=status.HTTP_201_CREATED)
def create_session(
    payload: SessionCreateIn,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> SessionOut:
    document = db.get(Document, payload.document_id)
    if document is None or (document.owner_id != user.id and document.visibility != "public"):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Không tìm thấy tài liệu")
    prior = (
        db.scalar(
            select(func.count(ReadingSession.id)).where(
                ReadingSession.user_id == user.id, ReadingSession.document_id == document.id
            )
        )
        or 0
    )
    session = ReadingSession(
        user_id=user.id,
        document_id=document.id,
        session_no=prior + 1,
        adaptive_enabled=payload.adaptive_enabled,
        initial_threshold=user.threshold,
    )
    db.add(session)
    try:
        with db.begin_nested():
            db.flush()
    except IntegrityError:
        # concurrent creation took this session_no; recompute once from the max.
        highest = (
            db.scalar(
                select(func.max(ReadingSession.session_no)).where(
                    ReadingSession.user_id == user.id,
                    ReadingSession.document_id == document.id,
                )
            )
            or 0
        )
        session = ReadingSession(
            user_id=user.id,
            document_id=document.id,
            session_no=highest + 1,
            adaptive_enabled=payload.adaptive_enabled,
            initial_threshold=user.threshold,
        )
        db.add(session)
        db.flush()
    return _session_out(session, document.title)


@router.get("/sessions", response_model=list[SessionOut])
def list_sessions(
    limit: int = 20,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> list[SessionOut]:
    rows = db.execute(
        select(ReadingSession, Document.title)
        .join(Document, Document.id == ReadingSession.document_id)
        .where(ReadingSession.user_id == user.id)
        .order_by(ReadingSession.started_at.desc())
        .limit(max(1, min(100, limit)))
    ).all()
    return [_session_out(session, title) for session, title in rows]


@router.get("/sessions/{session_id}", response_model=SessionOut)
def get_session(session: ReadingSession = Depends(get_owned_session)) -> SessionOut:
    return _session_out(session, session.document.title if session.document else None)


def _session_out(session: ReadingSession, document_title: str | None) -> SessionOut:
    return SessionOut.model_validate(session).model_copy(update={"document_title": document_title})


@router.post("/sessions/{session_id}/events", response_model=EventBatchOut)
def post_events(
    payload: EventBatchIn,
    session: ReadingSession = Depends(get_owned_session),
    db: Session = Depends(get_db),
) -> EventBatchOut:
    # validate every paragraph belongs to this session's document; atomic write (D-08)
    valid_paragraph_ids = set(
        db.scalars(select(Paragraph.id).where(Paragraph.document_id == session.document_id)).all()
    )
    for event in payload.events:
        if event.paragraph_id is not None and event.paragraph_id not in valid_paragraph_ids:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="paragraph_id không thuộc tài liệu của phiên",
            )

    rows = [
        Event(
            session_id=session.id,
            paragraph_id=event.paragraph_id,
            event_type=event.type,
            value=event.value,
            occurred_at=event.occurred_at or datetime.now(UTC),
        )
        for event in payload.events
    ]
    db.add_all(rows)
    db.flush()
    return EventBatchOut(accepted=len(rows))


# ---------------- paragraphs & contents ----------------


@router.get("/paragraphs/{paragraph_id}", response_model=ParagraphDetailOut)
def get_paragraph(
    paragraph_id: UUID,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> ParagraphDetailOut:
    paragraph = _paragraph_for_user(db, paragraph_id, user)
    sentences = [
        SentenceOut.model_validate(s) for s in sorted(paragraph.sentences, key=lambda x: x.ordinal)
    ]
    contents = [
        _content_out(c)
        for c in sorted(paragraph.contents, key=lambda x: x.type.value)
        if c.is_valid
    ]
    return ParagraphDetailOut(
        id=paragraph.id,
        ordinal=paragraph.ordinal,
        page_no=paragraph.page_no,
        bbox=paragraph.bbox,
        text=paragraph.text,
        char_start=paragraph.char_start,
        char_end=paragraph.char_end,
        intrinsic_score=paragraph.intrinsic_score,
        intrinsic_level=paragraph.intrinsic_level.value if paragraph.intrinsic_level else None,
        intrinsic_confidence=(
            paragraph.intrinsic_confidence.value if paragraph.intrinsic_confidence else None
        ),
        model_used=paragraph.model_used,
        is_prose=paragraph.is_prose,
        sentences=sentences,
        contents=contents,
    )


@router.get("/paragraphs/{paragraph_id}/contents", response_model=list[ContentOut])
def get_paragraph_contents(
    paragraph_id: UUID,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> list[ContentOut]:
    paragraph = _paragraph_for_user(db, paragraph_id, user)
    valid = [c for c in paragraph.contents if c.is_valid]
    return [_content_out(c) for c in sorted(valid, key=lambda x: x.type.value)]


@router.post("/paragraphs/{paragraph_id}/contents", response_model=list[ContentOut])
def ensure_paragraph_contents(
    paragraph_id: UUID,
    session_id: UUID | None = None,
    content_type: ContentType | None = None,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> list[ContentOut]:
    """Lazy on-demand content generation for paragraphs outside the pre-generated top-60.

    ``session_id`` links the returned material to the reading session so the
    dashboard can count lookups (C7). ``content_type`` narrows the set; when a
    term is requested it is recorded as a term lookup.
    """
    paragraph = _paragraph_for_user(db, paragraph_id, user)
    if not paragraph.is_prose:
        return []
    session = None
    if session_id is not None:
        session = db.get(ReadingSession, session_id)
        if (
            session is None
            or session.user_id != user.id
            or session.document_id != paragraph.document_id
        ):
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Không tìm thấy phiên"
            )
    types = (
        [content_type]
        if content_type is not None
        else [ContentType.summary, ContentType.explanation, ContentType.term]
    )
    out = []
    for ct in types:
        content = generate_content(db, paragraph, ct, user)
        if not content.is_valid:
            continue
        out.append(_content_out(content))
        if session is not None:
            db.add(
                Suggestion(
                    session_id=session.id,
                    paragraph_id=paragraph.id,
                    content_id=content.id,
                    type=SuggestionType(ct.value),
                    content=(content.payload or {}).get("content", ""),
                    citation=content.citation,
                    is_valid=content.is_valid,
                )
            )
    db.flush()
    return out


# ---------------- suggestions ----------------


@router.post("/suggestions", response_model=SuggestionOut, status_code=status.HTTP_201_CREATED)
def create_suggestion(
    payload: SuggestionCreateIn,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> SuggestionOut:
    session = db.get(ReadingSession, payload.session_id)
    if session is None or session.user_id != user.id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Không tìm thấy phiên đọc"
        )
    paragraph = db.get(Paragraph, payload.paragraph_id)
    if paragraph is None or paragraph.document_id != session.document_id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Không tìm thấy đoạn")

    content_type = ContentType(payload.type)
    content = generate_content(db, paragraph, content_type, user)
    suggestion = Suggestion(
        session_id=session.id,
        paragraph_id=paragraph.id,
        content_id=content.id,
        type=SuggestionType(content_type.value),
        content=(content.payload or {}).get("content", ""),
        citation=content.citation,
        is_valid=content.is_valid,
    )
    db.add(suggestion)
    db.flush()
    return SuggestionOut(
        id=suggestion.id,
        session_id=suggestion.session_id,
        paragraph_id=suggestion.paragraph_id,
        type=suggestion.type.value,
        content=suggestion.content,
        citation=suggestion.citation,
        is_valid=suggestion.is_valid,
        feedback=None,
    )


@router.post("/suggestions/{suggestion_id}/feedback", response_model=SuggestionOut)
def suggestion_feedback(
    suggestion_id: UUID,
    payload: FeedbackIn,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> SuggestionOut:
    suggestion = db.get(Suggestion, suggestion_id)
    if suggestion is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Không tìm thấy gợi ý")
    session = db.get(ReadingSession, suggestion.session_id)
    if session is None or session.user_id != user.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Không tìm thấy gợi ý")
    from app.models import FeedbackType

    suggestion.feedback = FeedbackType(payload.feedback)
    db.add(suggestion)
    db.flush()
    return SuggestionOut(
        id=suggestion.id,
        session_id=suggestion.session_id,
        paragraph_id=suggestion.paragraph_id,
        type=suggestion.type.value,
        content=suggestion.content,
        citation=suggestion.citation,
        is_valid=suggestion.is_valid,
        feedback=suggestion.feedback.value,
    )


# ---------------- quizzes ----------------


@router.get("/quizzes", response_model=list[QuizOut])
def list_quizzes(
    session_id: UUID,
    paragraph_id: UUID,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> list[QuizOut]:
    from app.models import Quiz

    session = db.get(ReadingSession, session_id)
    if session is None or session.user_id != user.id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Không tìm thấy phiên đọc"
        )
    rows = db.scalars(
        select(Quiz)
        .where(Quiz.session_id == session.id, Quiz.paragraph_id == paragraph_id)
        .order_by(Quiz.round_no)
    ).all()
    return [
        QuizOut(
            id=q.id,
            session_id=q.session_id,
            paragraph_id=q.paragraph_id,
            round_no=q.round_no,
            question_type=q.question_type,
            question=q.question,
            options=q.options,
            source_sentence=q.source_sentence,
            is_correct=q.is_correct,
            answer=quiz_service.decode_answer(q.answer) if q.is_correct is not None else None,
        )
        for q in rows
    ]


@router.post("/quizzes", response_model=QuizOut, status_code=status.HTTP_201_CREATED)
def create_quiz(
    payload: QuizCreateIn,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> QuizOut:
    session = db.get(ReadingSession, payload.session_id)
    if session is None or session.user_id != user.id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Không tìm thấy phiên đọc"
        )
    paragraph = db.get(Paragraph, payload.paragraph_id)
    if paragraph is None or paragraph.document_id != session.document_id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Không tìm thấy đoạn")
    from app.models import Content as ContentModel

    has_quiz = db.scalar(
        select(ContentModel.id).where(
            ContentModel.paragraph_id == paragraph.id,
            ContentModel.type == ContentType.quiz,
            ContentModel.is_valid.is_(True),
        )
    )
    if has_quiz is None:
        generate_content(db, paragraph, ContentType.quiz, user)
    try:
        quiz = quiz_service.build_quiz(db, session, paragraph, payload.round_no)
    except quiz_service.QuizConflictError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)
        ) from exc
    return QuizOut(
        id=quiz.id,
        session_id=quiz.session_id,
        paragraph_id=quiz.paragraph_id,
        round_no=quiz.round_no,
        question_type=quiz.question_type,
        question=quiz.question,
        options=quiz.options,
        source_sentence=quiz.source_sentence,
        is_correct=quiz.is_correct,
    )


@router.post("/quizzes/{quiz_id}/answer", response_model=QuizAnswerOut)
def answer_quiz(
    quiz_id: UUID,
    payload: QuizAnswerIn,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> QuizAnswerOut:
    from app.models import Quiz

    quiz = db.get(Quiz, quiz_id)
    if quiz is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Không tìm thấy câu hỏi")
    session = db.get(ReadingSession, quiz.session_id)
    if session is None or session.user_id != user.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Không tìm thấy câu hỏi")
    try:
        result = quiz_service.answer_quiz(db, quiz, payload.answer)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)
        ) from exc
    return QuizAnswerOut(**result)


# ---------------- dashboard ----------------


@router.get("/sessions/{session_id}/dashboard", response_model=DashboardOut)
def dashboard(
    session: ReadingSession = Depends(get_owned_session),
    db: Session = Depends(get_db),
) -> DashboardOut:
    return DashboardOut(**session_dashboard(db, session))


@router.get("/sessions/{session_id}/detail", response_model=SessionDetailOut)
def session_detail_view(
    session: ReadingSession = Depends(get_owned_session),
    db: Session = Depends(get_db),
) -> SessionDetailOut:
    base = _session_out(session, session.document.title if session.document else None)
    detail = session_detail(db, session)
    return SessionDetailOut(
        **base.model_dump(),
        paragraphs_read=detail["paragraphs_read"],
        total_paragraphs=detail["total_paragraphs"],
        quiz_accuracy=detail["quiz_accuracy"],
        terms_looked_up=detail["terms_looked_up"],
        paragraphs_not_mastered=detail["paragraphs_not_mastered"],
        paragraphs=detail["paragraphs"],
        quizzes=detail["quizzes"],
        terms=detail["terms"],
    )
