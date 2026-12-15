from __future__ import annotations

import time
from collections import defaultdict
from threading import Lock

from fastapi import Request, status
from fastapi.exceptions import HTTPException

from app.config import parse_rate_limit


class SlidingWindowLimiter:
    """In-process sliding-window limiter, keyed by an arbitrary string.

    Suitable for the single-process deployment described in the plan; the key
    must combine the scope (e.g. 'login') with client identity so limits do not
    bleed across routes.
    """

    def __init__(self) -> None:
        self._hits: dict[str, list[float]] = defaultdict(list)
        self._lock = Lock()

    def _prune(self, now: float, window_seconds: int) -> None:
        """Drop keys with no activity inside the window to bound memory."""
        cutoff = now - window_seconds
        stale = [key for key, hits in self._hits.items() if not hits or hits[-1] < cutoff]
        for key in stale:
            del self._hits[key]

    def check(self, key: str, limit: int, window_seconds: int) -> None:
        now = time.monotonic()
        cutoff = now - window_seconds
        with self._lock:
            if len(self._hits) > 10_000:
                self._prune(now, window_seconds)
            hits = [t for t in self._hits.get(key, []) if t >= cutoff]
            if len(hits) >= limit:
                self._hits[key] = hits
                raise HTTPException(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    detail="Bạn thao tác quá nhanh, vui lòng thử lại sau",
                )
            hits.append(now)
            self._hits[key] = hits


limiter = SlidingWindowLimiter()


def client_ip(request: Request) -> str:
    """Client address as seen by uvicorn.

    uvicorn's ``--proxy-headers`` (with ``--forwarded-allow-ips`` limited to the
    reverse proxy) already rewrites ``request.client`` from a trusted X-Forwarded-For,
    so we must NOT read the header here - a client could spoof it to bypass limits.
    """
    if request.client is not None:
        return request.client.host
    return "unknown"


def enforce(request: Request, scope: str, spec: str, *, subject: str | None = None) -> None:
    """Sliding-window check keyed by ``subject`` (e.g. user id) or else client IP.

    A7: login is limited per IP (unauthenticated), upload per authenticated user.
    """
    limit, window = parse_rate_limit(spec)
    identity = subject if subject is not None else client_ip(request)
    limiter.check(f"{scope}:{identity}", limit, window)
