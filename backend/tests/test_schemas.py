"""Unit tests for request/event schema validation (no DB)."""

from __future__ import annotations

import uuid

import pytest
from pydantic import ValidationError

from app.models import EventType
from app.schemas.auth import LoginIn, ProfileUpdate, RegisterIn
from app.schemas.learning import EventBatchIn, EventIn


def test_register_rejects_short_password() -> None:
    with pytest.raises(ValidationError):
        RegisterIn(email="a@example.com", password="short")


def test_register_rejects_bad_email() -> None:
    with pytest.raises(ValidationError):
        RegisterIn(email="not-an-email", password="password123")


def test_register_accepts_valid() -> None:
    payload = RegisterIn(email="a@example.com", password="password123")
    assert payload.email == "a@example.com"


def test_login_allows_short_password_field() -> None:
    # Login must accept any non-empty password (min_length=1) to allow legacy creds.
    assert LoginIn(email="a@example.com", password="x").password == "x"


@pytest.mark.parametrize("threshold", [2, 9, 0])
def test_profile_threshold_out_of_range(threshold: int) -> None:
    with pytest.raises(ValidationError):
        ProfileUpdate(threshold=threshold)


@pytest.mark.parametrize("threshold", [3, 5, 8])
def test_profile_threshold_in_range(threshold: int) -> None:
    assert ProfileUpdate(threshold=threshold).threshold == threshold


def test_event_batch_requires_at_least_one() -> None:
    with pytest.raises(ValidationError):
        EventBatchIn(events=[])


def test_event_batch_accepts_global_event_without_paragraph() -> None:
    batch = EventBatchIn(
        events=[{"type": "scroll", "value": {"scroll_pct": 0.5, "viewport_pct": 0.4}}]
    )
    assert len(batch.events) == 1


def test_event_visibility_requires_paragraph_id() -> None:
    with pytest.raises(ValidationError):
        EventIn(type=EventType.visibility, value={"visible": True, "ratio": 0.6}, paragraph_id=None)


def test_event_visibility_ratio_validated() -> None:
    pid = uuid.uuid4()
    with pytest.raises(ValidationError):
        EventIn(type=EventType.visibility, value={"visible": True, "ratio": 1.5}, paragraph_id=pid)
    ok = EventIn(type=EventType.visibility, value={"visible": True, "ratio": 0.5}, paragraph_id=pid)
    assert ok.paragraph_id == pid


def test_event_selection_requires_text() -> None:
    pid = uuid.uuid4()
    with pytest.raises(ValidationError):
        EventIn(
            type=EventType.selection,
            value={"text": "", "char_start": 0, "char_end": 3},
            paragraph_id=pid,
        )


def test_event_dwell_requires_non_negative_ints() -> None:
    pid = uuid.uuid4()
    with pytest.raises(ValidationError):
        EventIn(
            type=EventType.dwell,
            value={"dwell_ms": -1, "baseline_ms": 10, "ratio": 1.0},
            paragraph_id=pid,
        )
