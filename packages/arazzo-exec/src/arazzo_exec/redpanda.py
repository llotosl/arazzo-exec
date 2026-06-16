from __future__ import annotations

import json
import time
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class RedpandaMessage:
    topic: str
    key: str | None
    headers: dict[str, str]
    payload: Any


def _require_confluent() -> tuple[Any, Any, Any]:
    try:
        from confluent_kafka import Consumer, Producer, KafkaException  # type: ignore
    except Exception as exc:  # pragma: no cover - depends on optional extra
        raise RuntimeError("Redpanda steps require confluent-kafka. Install arazzo-exec with the [redpanda] or [all] extra.") from exc
    return Consumer, Producer, KafkaException


def produce_json(*, bootstrap_servers: str, topic: str, payload: Any, key: str | None = None, headers: dict[str, str] | None = None) -> None:
    _consumer, Producer, _kafka_exception = _require_confluent()
    producer = Producer({"bootstrap.servers": bootstrap_servers})
    producer.produce(topic, key=key, value=json.dumps(payload).encode("utf-8"), headers=list((headers or {}).items()))
    producer.flush(10)


def read_json(*, bootstrap_servers: str, topic: str, group_id: str, timeout_seconds: float, predicate: Any | None = None) -> RedpandaMessage:
    Consumer, _producer, _kafka_exception = _require_confluent()
    consumer = Consumer({
        "bootstrap.servers": bootstrap_servers,
        "group.id": group_id,
        "auto.offset.reset": "earliest",
        "enable.auto.commit": False,
    })
    consumer.subscribe([topic])
    deadline = time.time() + timeout_seconds
    try:
        while time.time() < deadline:
            msg = consumer.poll(0.5)
            if msg is None:
                continue
            if msg.error():
                continue
            raw = msg.value() or b"null"
            payload = json.loads(raw.decode("utf-8"))
            headers = {k: v.decode("utf-8") if isinstance(v, bytes) else str(v) for k, v in (msg.headers() or [])}
            key = msg.key().decode("utf-8") if msg.key() else None
            candidate = RedpandaMessage(topic=topic, key=key, headers=headers, payload=payload)
            if predicate is None or predicate(candidate):
                return candidate
        raise TimeoutError(f"No matching message read from topic {topic!r} within {timeout_seconds} seconds")
    finally:
        consumer.close()
