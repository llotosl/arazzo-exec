from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Mapping
from uuid import uuid4

from .payloads import EmptyPayload
from .types import EventSeverity


@dataclass(frozen=True, slots=True)
class ErrorInfo:
    type: str
    message: str
    traceback: str | None = None


@dataclass(frozen=True, slots=True)
class ExecutionEvent:
    id: str
    run_id: str
    parent_id: str | None
    type: str
    severity: EventSeverity
    timestamp: datetime
    workflow_id: str | None
    step_id: str | None
    attempt: int | None
    payload: object
    tags: Mapping[str, str] = field(default_factory=dict)
    error: ErrorInfo | None = None

    @classmethod
    def create(
        cls,
        *,
        run_id: str,
        type: str,
        severity: EventSeverity = EventSeverity.INFO,
        workflow_id: str | None = None,
        step_id: str | None = None,
        attempt: int | None = None,
        payload: object | None = None,
        parent_id: str | None = None,
        tags: Mapping[str, str] | None = None,
        error: ErrorInfo | None = None,
    ) -> "ExecutionEvent":
        return cls(
            id=str(uuid4()),
            run_id=run_id,
            parent_id=parent_id,
            type=type,
            severity=severity,
            timestamp=datetime.now(timezone.utc),
            workflow_id=workflow_id,
            step_id=step_id,
            attempt=attempt,
            payload=payload if payload is not None else EmptyPayload(),
            tags=dict(tags or {}),
            error=error,
        )
