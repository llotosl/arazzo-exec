from __future__ import annotations

from dataclasses import dataclass, field

from .event import ExecutionEvent
from .reader import EventReader
from .sink import EventSink


@dataclass(slots=True)
class EventRecorder(EventSink):
    events: list[ExecutionEvent] = field(default_factory=list)

    async def emit(self, event: ExecutionEvent) -> None:
        self.events.append(event)

    def reader(self) -> EventReader:
        return EventReader(tuple(self.events))
