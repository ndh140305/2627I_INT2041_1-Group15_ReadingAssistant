"""Unit tests for CPU-fallback content generation (no DB, no network)."""

from __future__ import annotations

import uuid

from sqlalchemy import func

from app.models import ContentType, Paragraph, Sentence
from app.services import generate


def _paragraph(text: str, sentences: list[str]) -> Paragraph:
    paragraph = Paragraph(id=uuid.uuid4(), document_id=uuid.uuid4(), ordinal=0, text=text)
    paragraph.sentences = [
        Sentence(
            paragraph_id=paragraph.id,
            ordinal=i,
            text=s,
            char_start=0,
            char_end=len(s),
        )
        for i, s in enumerate(sentences)
    ]
    return paragraph


def test_keyword_excludes_stopwords_and_short() -> None:
    keywords = generate._keyword("The quick reading comprehension improves reading skill", n=3)
    assert "the" not in keywords  # stopword + short
    assert all(len(w) >= 4 for w in keywords)
    assert "reading" in keywords


def test_fallback_summary_returns_valid_content() -> None:
    sentence_a = "Reading depends on many factors."
    sentence_b = "The surface structure matters."
    sentence_c = "Researchers debate formulas."
    paragraph = _paragraph(
        "Reading depends on many factors. The surface structure matters. "
        "Researchers debate formulas.",
        [sentence_a, sentence_b, sentence_c],
    )
    content = generate._fallback_summary(paragraph)
    assert content.type == ContentType.summary
    assert content.model == "fallback"
    assert content.payload["content"]
    assert content.citations  # at least one citation picked


def test_fallback_summary_handles_no_sentences() -> None:
    paragraph = _paragraph("A single run-on block with no sentence split.", [])
    content = generate._fallback_summary(paragraph)
    assert content.payload["content"]
    assert content.is_valid is True


def test_fallback_explanation_and_term() -> None:
    paragraph = _paragraph(
        "Bayesian optimization improves phase estimation accuracy significantly.",
        ["Bayesian optimization improves phase estimation accuracy significantly."],
    )
    explanation = generate._fallback_explanation(paragraph)
    assert explanation.type == ContentType.explanation
    assert explanation.payload["target"]

    term = generate._fallback_term(paragraph)
    assert term.type == ContentType.term
    assert term.payload["target"]


def test_fallback_quiz_builds_multiple_choice() -> None:
    paragraph = _paragraph(
        "Optimization improves estimation accuracy. Models learn from human labels.",
        ["Optimization improves estimation accuracy.", "Models learn from human labels."],
    )
    quiz = generate._fallback_quiz(paragraph)
    assert quiz.type == ContentType.quiz
    assert quiz.payload["question_type"] == "multiple_choice"
    choices = quiz.payload["options"]["choices"]
    assert len(choices) == 4
    assert quiz.payload["answer"] in choices


def test_build_from_gemini_rejects_missing_fields() -> None:
    assert generate._build_from_gemini(ContentType.summary, {}, ["s"]) is None
    assert generate._build_from_gemini(ContentType.summary, {"content": "x"}, ["s"]) is not None
    assert generate._build_from_gemini(ContentType.quiz, {"question": "q"}, ["s"]) is None
    quiz_ok = generate._build_from_gemini(
        ContentType.quiz,
        {
            "question_type": "multiple_choice",
            "question": "q",
            "options": {"choices": ["a", "b", "c", "d"]},
            "answer": "a",
        },
        ["s"],
    )
    assert quiz_ok is not None
    assert (
        generate._build_from_gemini(
            ContentType.quiz,
            {"question_type": "multiple_choice", "question": "q", "answer": "a"},
            ["s"],
        )
        is None
    )
    assert generate._build_from_gemini(ContentType.summary, "not-a-dict", ["s"]) is None


def test_build_from_gemini_copies_citations() -> None:
    data = {"content": "summary", "citations": [{"quote": "s"}]}
    out = generate._build_from_gemini(ContentType.summary, data, ["s"])
    assert out is not None
    assert out.citations == [{"quote": "s"}]
    assert out.model == generate.settings.gemini_model


def test_persist_returns_row_written_by_a_concurrent_request(client, db) -> None:
    """Running the app: the support panel sent two requests for the same paragraph;
    the second insert hit uq_contents_paragraph_type_valid while the savepoint was
    being opened (the row was added before it), so the except branch never ran and
    the user got "Lỗi máy chủ nội bộ". It must return the row the other request wrote."""
    from sqlalchemy import select
    from tests.conftest import auth_headers, register
    from tests.helpers import make_pdf, pdf_upload

    from app.models import Content
    from app.services.ingest import run_ingest

    token = register(client, "race@example.com")["access_token"]
    body = client.post(
        "/api/documents", headers=auth_headers(token), files=pdf_upload(make_pdf(pages=1))
    ).json()
    run_ingest(body["job_id"])
    paragraph = db.scalars(
        select(Paragraph).where(Paragraph.document_id == uuid.UUID(body["document_id"]))
    ).first()
    rows = sorted(paragraph.sentences, key=lambda s: s.ordinal)
    make = generate._FALLBACKS[ContentType.summary]

    first = generate._persist(db, paragraph, make(paragraph), rows)  # the other request
    db.commit()
    assert first.is_valid

    second = generate._persist(db, paragraph, make(paragraph), rows)  # this request
    assert second.id == first.id
    db.commit()  # the session is still usable
    count = db.scalar(
        select(func.count(Content.id)).where(
            Content.paragraph_id == paragraph.id, Content.type == ContentType.summary
        )
    )
    assert count == 1
