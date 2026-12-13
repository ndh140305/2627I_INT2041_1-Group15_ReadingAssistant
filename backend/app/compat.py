from __future__ import annotations

from datetime import timezone

# Python 3.10 compatibility: datetime.UTC exists only on 3.11+.
UTC = timezone.utc

__all__ = ["UTC"]
