from __future__ import annotations

from datetime import datetime, timedelta

from app.compat import UTC
from app.config import settings
from app.models import User
from app.services.generate import _paragraphs_generated_today, _quota_available, _roll_window
from app.services.quiz import decode_answer, encode_answer, grade


def _user(**kwargs) -> User:
    user = User(email="quota@example.com", password_hash="x", threshold=4)
    for key, value in kwargs.items():
        setattr(user, key, value)
    return user


def test_quota_window_resets_after_24h() -> None:
    user = _user(
        ai_generation_count=10, ai_generation_reset_at=datetime.now(UTC) - timedelta(hours=25)
    )
    _roll_window(user, datetime.now(UTC))
    assert user.ai_generation_count == 0


def test_quota_window_keeps_count_within_24h() -> None:
    user = _user(
        ai_generation_count=10, ai_generation_reset_at=datetime.now(UTC) - timedelta(hours=1)
    )
    _roll_window(user, datetime.now(UTC))
    assert user.ai_generation_count == 10


def test_quota_blocks_at_call_limit(db) -> None:
    user = _user(
        ai_generation_count=settings.ai_daily_call_limit,
        ai_generation_reset_at=datetime.now(UTC),
    )
    db.add(user)
    db.flush()
    assert _quota_available(db, user) is False


def test_quota_allows_under_call_limit(db) -> None:
    user = _user(ai_generation_count=0, ai_generation_reset_at=datetime.now(UTC))
    db.add(user)
    db.flush()
    assert _quota_available(db, user) is True
    assert _paragraphs_generated_today(db, user) == 0


def test_grade_matching_partial() -> None:
    expected = {"a": "one", "b": "two"}
    assert grade(expected, {"a": "one", "b": "two"}) == 1.0
    assert grade(expected, {"a": "one", "b": "wrong"}) == 0.5
    assert grade(expected, {"a": "x", "b": "y"}) == 0.0


def test_grade_scalar_and_bool() -> None:
    assert grade("word", "Word") == 1.0
    assert grade("word", "other") == 0.0
    assert grade("true", "true") == 1.0
    assert grade("true", "false") == 0.0


def test_answer_json_roundtrip() -> None:
    value = {"a": "one", "b": "two"}
    assert decode_answer(encode_answer(value)) == value
    assert decode_answer(encode_answer("plain")) == "plain"
    assert decode_answer(encode_answer(True)) == "true"
