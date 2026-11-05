from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

from app.db import Base
from app.models import Document, Learner, Paragraph, ReadingSession, Sentence


def test_schema_roundtrip() -> None:
    engine = create_engine("sqlite+pysqlite:///:memory:")
    Base.metadata.create_all(engine)

    with Session(engine) as session:
        learner = Learner(display_name="An", threshold=4)
        document = Document(title="Sample paper", is_single_column=True, split="train")
        session.add_all([learner, document])
        session.flush()

        paragraph = Paragraph(document_id=document.id, ordinal=0, text="Hello world.")
        reading = ReadingSession(learner_id=learner.id, document_id=document.id)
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

        assert session.scalar(select(Learner).where(Learner.id == learner.id)) is not None
        assert session.scalar(select(Paragraph).where(Paragraph.document_id == document.id))
        assert session.scalar(select(Sentence).where(Sentence.paragraph_id == paragraph.id))
        assert session.scalar(select(ReadingSession).where(ReadingSession.learner_id == learner.id))
