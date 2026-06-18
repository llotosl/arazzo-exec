from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class RetryPolicy:
    limit: int = 1
    retry_after_seconds: float | None = None
