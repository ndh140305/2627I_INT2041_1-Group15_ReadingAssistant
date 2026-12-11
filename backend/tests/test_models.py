from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

from app.db import Base
from app.models import Document, Paragraph, ReadingSession, Sentence, User


def test_schema_roundtrip() -> None:
    engine = create_engine("sqlite+pysqlite:///:memory:")
    Base.metadata.create_all(engine)

    with Session(engine) as session:
        user = User(email="an@example.com", password_hash="hash", display_name="An", threshold=4)
        document = Document(
            title="Sample paper", is_single_column=True, split="train", owner_id=None
        )
        session.add_all([user, document])
        session.flush()

        paragraph = Paragraph(document_id=document.id, ordinal=0, page_no=1, text="Hello world.")
        reading = ReadingSession(user_id=user.id, document_id=document.id)
        session.add_all([paragraph, reading])
        session.flush()

        sentence = Sentence(
            paragraph_id=paragraph.id,
            ordinal=0,
            text="Hello world.",
            char_start=0,
            char_end=12,
        )
        session.add(sentence)
        session.commit()

        assert session.scalar(select(User).where(User.id == user.id)) is not None
        assert session.scalar(select(Paragraph).where(Paragraph.document_id == document.id))
        assert session.scalar(select(Sentence).where(Sentence.paragraph_id == paragraph.id))
        assert session.scalar(select(ReadingSession).where(ReadingSession.user_id == user.id))
