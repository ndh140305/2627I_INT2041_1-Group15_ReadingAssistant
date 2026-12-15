"""Unit tests for the in-process sliding-window rate limiter."""

from __future__ import annotations

import pytest
from fastapi import HTTPException

from app.core.ratelimit import SlidingWindowLimiter


def test_allows_up_to_limit_then_blocks() -> None:
    limiter = SlidingWindowLimiter()
    for _ in range(3):
        limiter.check("scope:user", limit=3, window_seconds=60)
    with pytest.raises(HTTPException) as excinfo:
        limiter.check("scope:user", limit=3, window_seconds=60)
    assert excinfo.value.status_code == 429


def test_distinct_keys_are_independent() -> None:
    limiter = SlidingWindowLimiter()
    limiter.check("a", limit=1, window_seconds=60)
    # A different key still has budget.
    limiter.check("b", limit=1, window_seconds=60)
    with pytest.raises(HTTPException):
        limiter.check("a", limit=1, window_seconds=60)


def test_prune_drops_stale_keys() -> None:
    limiter = SlidingWindowLimiter()
    limiter.check("old", limit=5, window_seconds=60)
    assert "old" in limiter._hits
    # Force prune as if the window passed by using a zero-second window.
    limiter._prune(now=limiter._hits["old"][-1] + 120, window_seconds=60)
    assert "old" not in limiter._hits
