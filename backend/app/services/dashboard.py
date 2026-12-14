from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import (
    Event,
    EventType,
    Paragraph,
    Quiz,
    ReadingSession,
    Suggestion,
    SuggestionType,
)

# A paragraph counts as read only when it was substantially on screen (C7).
READ_VISIBILITY_THRESHOLD = 0.5


def _paragraphs_read(db: Session, session: ReadingSession) -> int:
    # Only prose counts: headings, author lines and captions are not "read" (C7).
    rows = db.execute(
        select(Event.paragraph_id, Event.value)
        .join(Paragraph, Paragraph.id == Event.paragraph_id)
        .where(
            Event.session_id == session.id,
            Event.event_type == EventType.visibility,
            Paragraph.is_prose.is_(True),
        )
    ).all()
    read: set = set()
    for paragraph_id, value in rows:
        ratio = (value or {}).get("ratio")
        if isinstance(ratio, (int, float)) and ratio >= READ_VISIBILITY_THRESHOLD:
            read.add(paragraph_id)
    return len(read)


def _final_round_quiz(db: Session, session: ReadingSession) -> list[Quiz]:
    """One quiz per paragraph: the highest round number that has been answered."""
    rows = db.scalars(
        select(Quiz).where(Quiz.session_id == session.id, Quiz.is_correct.is_not(None))
    ).all()
    latest: dict = {}
    for quiz in rows:
        current = latest.get(quiz.paragraph_id)
        if current is None or quiz.round_no > current.round_no:
            latest[quiz.paragraph_id] = quiz
    return list(latest.values())


def session_dashboard(db: Session, session: ReadingSession) -> dict:
    """Four metrics for the session dashboard (C7), with an empty-state flag."""
    total_paragraphs = (
        db.scalar(
            select(func.count(Paragraph.id)).where(
                Paragraph.document_id == session.document_id, Paragraph.is_prose.is_(True)
            )
        )
        or 0
    )

    paragraphs_read = _paragraphs_read(db, session)

    final_quizzes = _final_round_quiz(db, session)
    quiz_accuracy = None
    if final_quizzes:
        correct = sum(1 for q in final_quizzes if q.is_correct)
        quiz_accuracy = round(correct / len(final_quizzes), 4)

    terms_looked_up = (
        db.scalar(
            select(func.count(func.distinct(Suggestion.paragraph_id))).where(
                Suggestion.session_id == session.id, Suggestion.type == SuggestionType.term
            )
        )
        or 0
    )

    paragraphs_not_mastered = sum(1 for q in final_quizzes if q.is_correct is False)

    empty = paragraphs_read == 0 and not final_quizzes and terms_looked_up == 0

    return {
        "session_id": session.id,
        "paragraphs_read": paragraphs_read,
        "quiz_accuracy": quiz_accuracy,
        "terms_looked_up": terms_looked_up,
        "paragraphs_not_mastered": paragraphs_not_mastered,
        "empty": empty,
        "total_paragraphs": total_paragraphs,
    }
