from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum


class JobEventType(StrEnum):
    JOB_STARTED = "job.started"
    JOB_COMPLETED = "job.completed"
    JOB_FAILED = "job.failed"


@dataclass(frozen=True, slots=True)
class JobStartedPayload:
    command: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class JobCompletedPayload:
    exit_code: int
