from __future__ import annotations

import time
from collections import defaultdict
from threading import Lock

_windows: dict[str, list[float]] = defaultdict(list)
_lock = Lock()


def check_rate_limit(key: str, limit: int, window_seconds: int) -> bool:
    now = time.monotonic()
    cutoff = now - window_seconds
    with _lock:
        timestamps = [timestamp for timestamp in _windows[key] if timestamp > cutoff]
        if len(timestamps) >= limit:
            _windows[key] = timestamps
            return False
        timestamps.append(now)
        _windows[key] = timestamps
        return True
