from __future__ import annotations

import math
import time
from dataclasses import dataclass
from threading import Lock

from .models import RateLimitDecision


@dataclass(slots=True)
class _BucketState:
    tokens: float
    updated_at: float


class TokenBucketRateLimiter:
    """In-memory token bucket keyed by user_id/api_key/etc."""

    def __init__(self, capacity: int, refill_rate_per_second: float) -> None:
        if capacity <= 0:
            raise ValueError("capacity must be > 0")
        if refill_rate_per_second <= 0:
            raise ValueError("refill_rate_per_second must be > 0")
        self.capacity = capacity
        self.refill_rate_per_second = refill_rate_per_second
        self._states: dict[str, _BucketState] = {}
        self._lock = Lock()

    def allow(self, key: str, tokens: int = 1, now: float | None = None) -> RateLimitDecision:
        if tokens <= 0:
            raise ValueError("tokens must be > 0")
        if tokens > self.capacity:
            raise ValueError("requested tokens cannot exceed bucket capacity")

        current_time = time.monotonic() if now is None else now
        with self._lock:
            state = self._states.get(key)
            if state is None:
                state = _BucketState(tokens=float(self.capacity), updated_at=current_time)
                self._states[key] = state

            elapsed = max(0.0, current_time - state.updated_at)
            refilled = min(self.capacity, state.tokens + elapsed * self.refill_rate_per_second)

            if refilled >= tokens:
                remaining_tokens = refilled - tokens
                state.tokens = remaining_tokens
                state.updated_at = current_time
                return RateLimitDecision(
                    key=key,
                    algorithm="token_bucket",
                    allowed=True,
                    remaining=math.floor(remaining_tokens),
                    retry_after_seconds=0.0,
                    limit=self.capacity,
                    metadata={
                        "requested_tokens": tokens,
                        "available_tokens": round(refilled, 6),
                        "refill_rate_per_second": self.refill_rate_per_second,
                    },
                )

            missing_tokens = tokens - refilled
            retry_after = missing_tokens / self.refill_rate_per_second
            state.tokens = refilled
            state.updated_at = current_time
            return RateLimitDecision(
                key=key,
                algorithm="token_bucket",
                allowed=False,
                remaining=math.floor(refilled),
                retry_after_seconds=retry_after,
                limit=self.capacity,
                metadata={
                    "requested_tokens": tokens,
                    "available_tokens": round(refilled, 6),
                    "refill_rate_per_second": self.refill_rate_per_second,
                },
            )
