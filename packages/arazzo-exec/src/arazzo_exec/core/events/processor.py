from __future__ import annotations

from abc import ABC, abstractmethod

from .event import ExecutionEvent


class EventProcessor(ABC):
    @abstractmethod
    def process(self, event: ExecutionEvent) -> ExecutionEvent:
        raise NotImplementedError
