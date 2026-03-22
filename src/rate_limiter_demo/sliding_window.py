from __future__ import annotations

import time
from collections import deque
from threading import Lock

from .models import RateLimitDecision


class SlidingWindowRateLimiter:
    """Exact sliding window using per-key timestamp deque."""

    def __init__(self, limit: int, window_seconds: float) -> None:
        if limit <= 0:
            raise ValueError("limit must be > 0")
        if window_seconds <= 0:
            raise ValueError("window_seconds must be > 0")
        self.limit = limit
        self.window_seconds = window_seconds
        self._events: dict[str, deque[float]] = {}
        self._lock = Lock()

    def allow(self, key: str, now: float | None = None) -> RateLimitDecision:
        current_time = time.monotonic() if now is None else now
        cutoff = current_time - self.window_seconds

        with self._lock:
            q = self._events.setdefault(key, deque())
            while q and q[0] <= cutoff:
                q.popleft()

            used = len(q)
            if used < self.limit:
                q.append(current_time)
                remaining = self.limit - len(q)
                return RateLimitDecision(
                    key=key,
                    algorithm="sliding_window",
                    allowed=True,
                    remaining=remaining,
                    retry_after_seconds=0.0,
                    limit=self.limit,
                    metadata={
                        "window_seconds": self.window_seconds,
                        "events_in_window": len(q),
                    },
                )

            retry_after = q[0] + self.window_seconds - current_time
            return RateLimitDecision(
                key=key,
                algorithm="sliding_window",
                allowed=False,
                remaining=0,
                retry_after_seconds=max(0.0, retry_after),
                limit=self.limit,
                metadata={
                    "window_seconds": self.window_seconds,
                    "events_in_window": len(q),
                },
            )
