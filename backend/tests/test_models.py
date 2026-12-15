from __future__ import annotations

from sqlalchemy import select

from app.models import Document, Paragraph, ReadingSession, Sentence, User


def test_schema_roundtrip(db) -> None:
    user = User(email="an@example.com", password_hash="x", display_name="An", threshold=4)
    document = Document(owner_id=None, title="Sample paper", is_single_column=True, split="train")
    db.add_all([user, document])
    db.flush()

    paragraph = Paragraph(document_id=document.id, ordinal=0, text="Hello world.", page_no=1)
    reading = ReadingSession(user_id=user.id, document_id=document.id)
    db.add_all([paragraph, reading])
    db.flush()

    sentence = Sentence(
        paragraph_id=paragraph.id,
        ordinal=0,
        text="Hello world.",
        char_start=0,
        char_end=12,
    )
    db.add(sentence)
    db.commit()

    assert db.scalar(select(User).where(User.id == user.id)) is not None
    assert db.scalar(select(Paragraph).where(Paragraph.document_id == document.id))
    assert db.scalar(select(Sentence).where(Sentence.paragraph_id == paragraph.id))
    assert db.scalar(select(ReadingSession).where(ReadingSession.user_id == user.id))


def test_no_legacy_learners_table() -> None:
    from app.db import Base

    assert "learners" not in Base.metadata.tables
    assert "users" in Base.metadata.tables
    assert "refresh_tokens" in Base.metadata.tables
    assert "ingest_jobs" in Base.metadata.tables
    assert "contents" in Base.metadata.tables
