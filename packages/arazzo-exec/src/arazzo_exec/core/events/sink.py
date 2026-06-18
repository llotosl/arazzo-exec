from __future__ import annotations

from abc import ABC, abstractmethod

from .event import ExecutionEvent


class EventSink(ABC):
    @abstractmethod
    async def emit(self, event: ExecutionEvent) -> None:
        raise NotImplementedError


class NullEventSink(EventSink):
    async def emit(self, event: ExecutionEvent) -> None:
        return None
