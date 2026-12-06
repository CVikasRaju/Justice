"""In-memory sliding-window rate limiter for API abuse & DoS protection.

Enforces per-user and per-IP sliding-window budgets matching
`docs/SECURITY_AND_PRIVACY.md`:
- Paid/authenticated AI analysis & drafting: 20 req / 60s per user
- OCR & document uploads: 5 req / 600s (10 min) per user
- Auth / onboarding / checkout: 5 req / 60s per IP or user
"""

from __future__ import annotations

import threading
import time
from collections import defaultdict, deque
from collections.abc import Callable


class RateLimitError(Exception):
    def __init__(self, retry_after_seconds: int, detail: str) -> None:
        super().__init__(detail)
        self.status_code = 429
        self.retry_after_seconds = max(retry_after_seconds, 1)
        self.detail = detail


class SlidingWindowRateLimiter:
    """Thread-safe sliding-window rate limiter keyed by scope + subject."""

    def __init__(self, clock: Callable[[], float] | None = None) -> None:
        self._clock = clock or time.monotonic
        self._buckets: dict[str, deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def check(
        self,
        *,
        scope: str,
        subject: str,
        limit: int,
        window_seconds: int,
        detail: str = "Too many requests. Please try again shortly.",
    ) -> None:
        if limit <= 0 or window_seconds <= 0:
            return

        now = self._clock()
        cutoff = now - float(window_seconds)
        key = f"{scope}:{subject}"

        with self._lock:
            bucket = self._buckets[key]
            while bucket and bucket[0] <= cutoff:
                bucket.popleft()

            if len(bucket) >= limit:
                oldest = bucket[0]
                retry_after = int(max(1.0, (oldest + float(window_seconds)) - now))
                raise RateLimitError(retry_after, detail)

            bucket.append(now)
