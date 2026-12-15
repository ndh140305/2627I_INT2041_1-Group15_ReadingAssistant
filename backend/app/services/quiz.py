from __future__ import annotations

import json
import re
from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import Content, ContentType, Paragraph, QuestionType, Quiz, ReadingSession

_WS = re.compile(r"\s+")


class QuizConflictError(Exception):
    """The (session, paragraph, round) quiz already exists."""


def encode_answer(value) -> str:
    """Store non-scalar answers (matching maps) as JSON in the Text column."""
    if isinstance(value, (dict, list)):
        return json.dumps(value, ensure_ascii=False)
    if isinstance(value, bool):
        return "true" if value else "false"
    return str(value)


def decode_answer(raw: str | None):
    """Inverse of :func:`encode_answer`; returns a dict/list or the plain string."""
    if raw is None:
        return None
    stripped = raw.strip()
    if stripped[:1] in "{[":
        try:
            return json.loads(stripped)
        except json.JSONDecodeError:
            return raw
    return raw


def normalize_answer(value) -> str:
    if isinstance(value, bool):
        return "true" if value else "false"
    text = str(value).strip().lower()
    text = _WS.sub(" ", text)
    return text.rstrip(".!?;:,")


def answers_match(expected, given) -> bool:
    """Exact (normalized) match; used for single-answer quiz types."""
    if isinstance(expected, bool):
        return normalize_answer(expected) == normalize_answer(given)
    return normalize_answer(expected) == normalize_answer(given)


def grade(expected, given) -> float:
    """Fraction correct in 0..1. Matching answers are graded per pair (C6)."""
    if not isinstance(expected, dict) or not isinstance(given, dict):
        return 1.0 if answers_match(expected, given) else 0.0
    if not expected:
        return 1.0
    correct = 0
    for key, want in expected.items():
        if key in given and normalize_answer(want) == normalize_answer(given[key]):
            correct += 1
    return round(correct / len(expected), 4)


@dataclass
class QuizSpec:
    question_type: QuestionType
    question: str
    options: dict | None
    answer: object
    source_sentence: str


# Round 2 rotates between formats we can build meaningfully from a single sentence.
# "matching" is only used when the generator supplies real pairs; the fallback
# cannot invent them, so it is excluded from the rotation.
_ORDER = [QuestionType.multiple_choice, QuestionType.true_false, QuestionType.fill_blank]


def _from_content(content: Content) -> QuizSpec | None:
    payload = content.payload or {}
    if content.type != ContentType.quiz:
        return None
    qtype = payload.get("question_type", "fill_blank")
    try:
        qtype_enum = QuestionType(qtype)
    except ValueError:
        qtype_enum = QuestionType.fill_blank
    return QuizSpec(
        question_type=qtype_enum,
        question=payload.get("question", ""),
        options=payload.get("options"),
        answer=payload.get("answer", ""),
        source_sentence=content.citation or "",
    )


_TRUE_WORDS = ("is", "are", "was", "were", "can", "must", "will", "does", "include")


def _negate(sentence: str) -> str:
    """Make a true statement false for a true/false round (heuristic, documented).

    Inserts "not" after the first auxiliary verb if one exists, otherwise prepends
    "It is not true that ". Deterministic so the round can be graded.
    """
    words = sentence.split()
    for index, word in enumerate(words):
        if word.lower() in _TRUE_WORDS:
            words.insert(index + 1, "not")
            return " ".join(words)
    return "It is not true that " + sentence


def _rewrite_as(spec: QuizSpec, target: QuestionType, paragraph: Paragraph) -> QuizSpec:
    """Transform a quiz into another format using the same source sentence (round 2)."""
    sentence = spec.source_sentence or ""
    if not sentence and paragraph.sentences:
        sentence = sorted(paragraph.sentences, key=lambda s: s.ordinal)[0].text
    if target == QuestionType.true_false:
        # Alternate: half the statements are negated so the answer is not always "true".
        if len(sentence) % 2 == 0:
            statement = _negate(sentence)
            answer = "false"
        else:
            statement = sentence
            answer = "true"
        return QuizSpec(
            question_type=QuestionType.true_false,
            question=statement,
            options={"choices": ["true", "false"]},
            answer=answer,
            source_sentence=sentence,
        )
    if target == QuestionType.matching:
        words = [w for w in re.findall(r"[A-Za-z]{5,}", sentence)][:2]
        left = words or ["term"]
        right = list(left)
        right.reverse()
        return QuizSpec(
            question_type=QuestionType.matching,
            question="Nối mỗi từ với chính nó trong câu nguồn" if words else sentence,
            options={"left": left, "right": right},
            answer=dict(zip(left, left, strict=False)),
            source_sentence=sentence,
        )
    # fall back to fill_blank derived from the source sentence
    tokens = re.findall(r"[A-Za-z]{5,}", sentence)
    blank = max(tokens, key=len) if tokens else "content"
    return QuizSpec(
        question_type=QuestionType.fill_blank,
        question=sentence.replace(blank, "_____", 1),
        options=None,
        answer=blank,
        source_sentence=sentence,
    )


def build_quiz(db: Session, session: ReadingSession, paragraph: Paragraph, round_no: int) -> Quiz:
    """Create a quiz for (session, paragraph, round_no).

    Raises ``QuizConflictError`` if that round already exists (docs/CONTRACTS/api.md
    specifies 409 for a duplicate round).
    """
    quiz_content = db.scalar(
        select(Content).where(
            Content.paragraph_id == paragraph.id,
            Content.type == ContentType.quiz,
            Content.is_valid.is_(True),
        )
    )
    if quiz_content is None:
        raise ValueError("Chưa có nội dung quiz cho đoạn này")

    spec = _from_content(quiz_content)
    if spec is None:
        raise ValueError("Nội dung quiz không hợp lệ")

    if round_no >= 2:
        # Round 2 (C6): fully wrong round 1 -> change format; partial -> keep format
        # (new question content is created lazily by create_quiz when missing).
        round1 = db.scalar(
            select(Quiz).where(
                Quiz.session_id == session.id,
                Quiz.paragraph_id == paragraph.id,
                Quiz.round_no == 1,
            )
        )
        if round1 is not None and round1.is_correct is False and not round1.partial_score:
            idx = _ORDER.index(spec.question_type)
            target = _ORDER[(idx + 1) % len(_ORDER)]
            spec = _rewrite_as(spec, target, paragraph)

    quiz = Quiz(
        session_id=session.id,
        paragraph_id=paragraph.id,
        round_no=round_no,
        question_type=spec.question_type,
        question=spec.question,
        options=spec.options,
        answer=encode_answer(spec.answer),
        source_sentence=spec.source_sentence,
        is_correct=None,
    )
    db.add(quiz)
    try:
        with db.begin_nested():
            db.flush()
    except IntegrityError as exc:
        raise QuizConflictError("Vòng này đã tồn tại") from exc
    return quiz


def answer_quiz(db: Session, quiz: Quiz, given) -> dict:
    if quiz.answer is None:
        raise ValueError("Quiz không có đáp án")
    if quiz.is_correct is not None:
        raise ValueError("Câu này đã được trả lời")
    partial = grade(decode_answer(quiz.answer), given)
    is_correct = partial >= 1.0
    quiz.is_correct = is_correct
    quiz.partial_score = partial
    db.add(quiz)
    db.flush()

    next_round: int | None = None
    if not is_correct and quiz.round_no == 1:
        next_round = 2
    return {
        "quiz_id": quiz.id,
        "is_correct": is_correct,
        "partial": partial,
        "correct_answer": decode_answer(quiz.answer),
        "source_sentence": quiz.source_sentence,
        "next_round": next_round,
        "done": next_round is None,
    }
