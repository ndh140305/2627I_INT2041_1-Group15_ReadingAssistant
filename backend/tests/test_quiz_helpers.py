"""Unit tests for quiz helpers not covered elsewhere (rewrite/negate/parse)."""

from __future__ import annotations

import uuid

from app.models import Content, ContentType, Paragraph, QuestionType
from app.services import quiz


def test_negate_inserts_not_after_auxiliary() -> None:
    assert "not" in quiz._negate("The result is significant").split()


def test_negate_handles_sentence_without_auxiliary() -> None:
    negated = quiz._negate("Results matter")
    assert negated.startswith("It is not true that")


def test_rewrite_as_true_false_is_deterministic() -> None:
    spec = quiz.QuizSpec(
        question_type=QuestionType.fill_blank,
        question="_____ matters.",
        options=None,
        answer="Result",
        source_sentence="Result matters for the study.",
    )
    paragraph = Paragraph(id=uuid.uuid4(), document_id=uuid.uuid4(), ordinal=0, text="x")
    a = quiz._rewrite_as(spec, QuestionType.true_false, paragraph)
    b = quiz._rewrite_as(spec, QuestionType.true_false, paragraph)
    assert a.question == b.question
    assert a.answer == b.answer
    assert a.answer in {"true", "false"}


def test_rewrite_as_fill_blank_produces_blank() -> None:
    spec = quiz.QuizSpec(
        question_type=QuestionType.true_false,
        question="statement",
        options=None,
        answer="true",
        source_sentence="Optimization improves estimation accuracy.",
    )
    paragraph = Paragraph(id=uuid.uuid4(), document_id=uuid.uuid4(), ordinal=0, text="x")
    out = quiz._rewrite_as(spec, QuestionType.fill_blank, paragraph)
    assert out.question_type == QuestionType.fill_blank
    assert "_____" in out.question
    assert out.answer


def test_from_content_parses_quiz_payload() -> None:
    content = Content(
        id=uuid.uuid4(),
        paragraph_id=uuid.uuid4(),
        type=ContentType.quiz,
        payload={
            "question_type": "true_false",
            "question": "Statement",
            "options": {"choices": ["true", "false"]},
            "answer": "true",
        },
        is_valid=True,
    )
    spec = quiz._from_content(content)
    assert spec is not None
    assert spec.question_type == QuestionType.true_false
    assert spec.answer == "true"


def test_from_content_returns_none_for_non_quiz() -> None:
    content = Content(
        id=uuid.uuid4(),
        paragraph_id=uuid.uuid4(),
        type=ContentType.summary,
        payload={"content": "x"},
        is_valid=True,
    )
    assert quiz._from_content(content) is None


def test_answers_match_normalizes_case_and_whitespace() -> None:
    assert quiz.answers_match("Optimization", "  optimization ") is True
    assert quiz.answers_match("true", True) is True
    assert quiz.answers_match("a", "b") is False
