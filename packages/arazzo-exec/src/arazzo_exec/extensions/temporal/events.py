from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum


class TemporalEventType(StrEnum):
    TEMPORAL_WORKFLOW_STARTED = "temporal.workflow.started"
    TEMPORAL_WORKFLOW_COMPLETED = "temporal.workflow.completed"
    TEMPORAL_ACTIVITY_STARTED = "temporal.activity.started"
    TEMPORAL_ACTIVITY_COMPLETED = "temporal.activity.completed"


@dataclass(frozen=True, slots=True)
class TemporalStartedPayload:
    action: str
    target: str
    workflow_id: str | None = None
    task_queue: str | None = None


@dataclass(frozen=True, slots=True)
class TemporalCompletedPayload:
    action: str
    target: str
