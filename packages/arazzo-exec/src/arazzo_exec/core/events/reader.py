from __future__ import annotations

from collections import Counter
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from .event import ExecutionEvent
from .types import EventSeverity


@dataclass(frozen=True, slots=True)
class EventTimelineItem:
    index: int
    timestamp: datetime | str
    type: str
    severity: str
    workflow_id: str | None
    step_id: str | None
    attempt: int | None
    message: str | None


@dataclass(frozen=True, slots=True)
class EventReader:
    _events: tuple[ExecutionEvent, ...]

    @classmethod
    def from_events(cls, events: Iterable[ExecutionEvent]) -> "EventReader":
        return cls(tuple(events))

    def all(self) -> tuple[ExecutionEvent, ...]:
        return self._events

    def __iter__(self):
        return iter(self._events)

    def __len__(self) -> int:
        return len(self._events)

    def first(self) -> ExecutionEvent | None:
        return self._events[0] if self._events else None

    def last(self) -> ExecutionEvent | None:
        return self._events[-1] if self._events else None

    def by_type(self, event_type: str) -> tuple[ExecutionEvent, ...]:
        return tuple(event for event in self._events if event.type == event_type)

    def by_workflow(self, workflow_id: str) -> tuple[ExecutionEvent, ...]:
        return tuple(event for event in self._events if event.workflow_id == workflow_id)

    def by_step(self, step_id: str) -> tuple[ExecutionEvent, ...]:
        return tuple(event for event in self._events if event.step_id == step_id)

    def by_run(self, run_id: str) -> tuple[ExecutionEvent, ...]:
        return tuple(event for event in self._events if event.run_id == run_id)

    def by_severity(self, severity: EventSeverity | str) -> tuple[ExecutionEvent, ...]:
        expected = str(severity)
        return tuple(event for event in self._events if str(event.severity) == expected)

    def errors(self) -> tuple[ExecutionEvent, ...]:
        return tuple(event for event in self._events if event.error is not None or event.severity == EventSeverity.ERROR)

    def failed_steps(self) -> tuple[str, ...]:
        seen: set[str] = set()
        failed: list[str] = []
        for event in self.errors():
            if event.step_id is not None and event.step_id not in seen:
                failed.append(event.step_id)
                seen.add(event.step_id)
        return tuple(failed)

    def count_by_type(self) -> Mapping[str, int]:
        return dict(Counter(event.type for event in self._events))

    def timeline(self) -> tuple[EventTimelineItem, ...]:
        return tuple(_timeline_item(index, event) for index, event in enumerate(self._events))


@dataclass(frozen=True, slots=True)
class JsonlEventRecord:
    raw: Mapping[str, Any]

    @property
    def type(self) -> str:
        return str(self.raw.get("type", ""))

    @property
    def severity(self) -> str:
        return str(self.raw.get("severity", ""))

    @property
    def run_id(self) -> str | None:
        value = self.raw.get("run_id") or self.raw.get("runId")
        return None if value is None else str(value)

    @property
    def workflow_id(self) -> str | None:
        value = self.raw.get("workflow_id") or self.raw.get("workflowId")
        return None if value is None else str(value)

    @property
    def step_id(self) -> str | None:
        value = self.raw.get("step_id") or self.raw.get("stepId")
        return None if value is None else str(value)

    @property
    def error(self) -> Mapping[str, Any] | None:
        error = self.raw.get("error")
        return error if isinstance(error, Mapping) else None


@dataclass(frozen=True, slots=True)
class JsonlEventReader:
    records: tuple[JsonlEventRecord, ...]

    @classmethod
    def from_records(cls, records: Iterable[Mapping[str, Any]]) -> "JsonlEventReader":
        return cls(tuple(JsonlEventRecord(raw=dict(record)) for record in records))

    def all(self) -> tuple[JsonlEventRecord, ...]:
        return self.records

    def __iter__(self):
        return iter(self.records)

    def __len__(self) -> int:
        return len(self.records)

    def by_type(self, event_type: str) -> tuple[JsonlEventRecord, ...]:
        return tuple(record for record in self.records if record.type == event_type)

    def by_step(self, step_id: str) -> tuple[JsonlEventRecord, ...]:
        return tuple(record for record in self.records if record.step_id == step_id)

    def by_workflow(self, workflow_id: str) -> tuple[JsonlEventRecord, ...]:
        return tuple(record for record in self.records if record.workflow_id == workflow_id)

    def errors(self) -> tuple[JsonlEventRecord, ...]:
        return tuple(record for record in self.records if record.error is not None or record.severity == EventSeverity.ERROR)

    def count_by_type(self) -> Mapping[str, int]:
        return dict(Counter(record.type for record in self.records))


def _timeline_item(index: int, event: ExecutionEvent) -> EventTimelineItem:
    message = None
    if event.error is not None:
        message = event.error.message
    elif hasattr(event.payload, "message"):
        message = getattr(event.payload, "message")
    return EventTimelineItem(
        index=index,
        timestamp=event.timestamp,
        type=event.type,
        severity=str(event.severity),
        workflow_id=event.workflow_id,
        step_id=event.step_id,
        attempt=event.attempt,
        message=message,
    )
