from __future__ import annotations

from dataclasses import dataclass, field
from typing import Sequence

from .event import ExecutionEvent
from .processor import EventProcessor
from .sink import EventSink, NullEventSink


@dataclass(slots=True)
class EventBus:
    sinks: Sequence[EventSink] = field(default_factory=lambda: (NullEventSink(),))
    processors: Sequence[EventProcessor] = field(default_factory=tuple)

    async def emit(self, event: ExecutionEvent) -> None:
        processed = event
        for processor in self.processors:
            processed = processor.process(processed)
        for sink in self.sinks:
            await sink.emit(processed)
