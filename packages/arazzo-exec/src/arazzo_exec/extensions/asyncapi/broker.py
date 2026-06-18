from __future__ import annotations

import asyncio
from collections import defaultdict
from dataclasses import dataclass, field
from typing import Any, Callable


@dataclass(frozen=True, slots=True)
class AsyncApiMessage:
    channel: str
    payload: Any
    headers: dict[str, Any] = field(default_factory=dict)
    correlation_id: Any | None = None


class InMemoryAsyncApiBroker:
    def __init__(self) -> None:
        self._messages: dict[str, list[AsyncApiMessage]] = defaultdict(list)
        self._condition = asyncio.Condition()

    async def send(self, message: AsyncApiMessage) -> None:
        async with self._condition:
            self._messages[message.channel].append(message)
            self._condition.notify_all()

    async def receive(
        self,
        channel: str,
        *,
        timeout_seconds: float,
        predicate: Callable[[AsyncApiMessage], bool] | None = None,
    ) -> AsyncApiMessage:
        predicate = predicate or (lambda _message: True)
        loop = asyncio.get_running_loop()
        deadline = loop.time() + timeout_seconds
        async with self._condition:
            while True:
                queue = self._messages[channel]
                for index, message in enumerate(queue):
                    if predicate(message):
                        return queue.pop(index)
                remaining = deadline - loop.time()
                if remaining <= 0:
                    raise TimeoutError(f"Timed out waiting for AsyncAPI message on channel {channel!r}")
                await asyncio.wait_for(self._condition.wait(), timeout=remaining)
