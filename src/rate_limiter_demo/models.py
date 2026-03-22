from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass(slots=True)
class RateLimitDecision:
    key: str
    algorithm: str
    allowed: bool
    remaining: int
    retry_after_seconds: float
    limit: int
    metadata: dict[str, Any]

    def to_dict(self) -> dict[str, Any]:
        return {
            "key": self.key,
            "algorithm": self.algorithm,
            "allowed": self.allowed,
            "remaining": self.remaining,
            "retry_after_seconds": round(self.retry_after_seconds, 6),
            "limit": self.limit,
            "metadata": self.metadata,
        }
