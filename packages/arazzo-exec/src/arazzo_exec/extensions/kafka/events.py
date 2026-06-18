from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any, Mapping


class KafkaEventType(StrEnum):
    KAFKA_MESSAGE_SENT = "kafka.message.sent"
    KAFKA_MESSAGE_RECEIVED = "kafka.message.received"


@dataclass(frozen=True, slots=True)
class KafkaMessageSentPayload:
    topic: str
    key: str | None = None
    headers: Mapping[str, Any] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class KafkaMessageReceivedPayload:
    topic: str
    key: str | None = None
    headers: Mapping[str, Any] = field(default_factory=dict)
