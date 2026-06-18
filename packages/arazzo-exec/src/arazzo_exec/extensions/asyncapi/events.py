from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any, Mapping


class AsyncApiEventType(StrEnum):
    MESSAGE_SENT = "asyncapi.message.sent"
    MESSAGE_RECEIVED = "asyncapi.message.received"


@dataclass(frozen=True, slots=True)
class AsyncApiMessageSentPayload:
    source_name: str
    channel: str
    action: str
    headers: Mapping[str, Any] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class AsyncApiMessageReceivedPayload:
    source_name: str
    channel: str
    action: str
    headers: Mapping[str, Any] = field(default_factory=dict)
