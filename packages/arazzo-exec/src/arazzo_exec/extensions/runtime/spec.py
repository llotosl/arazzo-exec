from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class TimeoutSpec:
    milliseconds: int | None = None
    seconds: float | None = None

    @property
    def timeout_seconds(self) -> float:
        if self.seconds is not None:
            return float(self.seconds)
        if self.milliseconds is not None:
            return float(self.milliseconds) / 1000.0
        return 30.0


@dataclass(frozen=True, slots=True)
class RetrySpec:
    limit: int = 1
    delay_ms: int = 0
