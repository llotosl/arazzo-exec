from __future__ import annotations

import asyncio
import json
import os
import time
from dataclasses import dataclass
from typing import Any

from arazzo_exec.core.errors import ArazzoExecutionError
from arazzo_exec.core.events import EventSeverity, ExecutionEvent
from arazzo_exec.core.execution import StepExecutionRequest, StepResult
from arazzo_exec.core.extensions import StepExecutor
from arazzo_exec.core.operations import AsyncApiOperationMetadata

from .events import KafkaEventType, KafkaMessageReceivedPayload, KafkaMessageSentPayload
from .spec import KafkaStepSpec


@dataclass(frozen=True, slots=True)
class KafkaMessage:
    topic: str
    key: str | None
    headers: dict[str, str]
    payload: Any


class KafkaAsyncApiStepExecutor(StepExecutor):
    async def execute(self, request: StepExecutionRequest, spec: object | None) -> StepResult:
        if not isinstance(spec, KafkaStepSpec):
            raise ArazzoExecutionError("x-ae-kafka spec did not load as KafkaStepSpec")
        evaluator = request.evaluator()
        topic = evaluator.evaluate(spec.topic) if spec.topic is not None else None
        if topic is None and request.planned_step.resolved_operation is not None:
            resolved = request.planned_step.resolved_operation
            if resolved.source_type != "asyncapi":
                raise ArazzoExecutionError(f"Kafka executor expected AsyncAPI operation, got {resolved.source_type!r}")
            metadata = resolved.metadata
            if not isinstance(metadata, AsyncApiOperationMetadata):
                raise ArazzoExecutionError("Resolved AsyncAPI operation has invalid metadata")
            topic = metadata.channel_address or metadata.channel_key or resolved.operation_key
        if not topic:
            raise ArazzoExecutionError("Kafka step requires x-ae-kafka.topic or AsyncAPI operation/channel")
        topic = str(topic)
        bootstrap = _bootstrap_servers(spec, request)
        action = (request.step.action or "receive").lower()
        if action == "send":
            payload = evaluator.evaluate(spec.payload if spec.payload is not None else (request.step.request_body.payload if request.step.request_body else {}))
            key = evaluator.evaluate(spec.key) if spec.key is not None else None
            headers = {str(k): str(v) for k, v in evaluator.evaluate(dict(spec.headers)).items()}
            await asyncio.to_thread(_produce_json, bootstrap, topic, payload, None if key is None else str(key), headers)
            await request.services.event_bus.emit(
                ExecutionEvent.create(
                    run_id=request.run_state.run_id,
                    type=KafkaEventType.KAFKA_MESSAGE_SENT,
                    severity=EventSeverity.INFO,
                    workflow_id=request.workflow.workflow_id,
                    step_id=request.step.step_id,
                    attempt=request.attempt_state.attempt,
                    payload=KafkaMessageSentPayload(topic=topic, key=None if key is None else str(key), headers=headers),
                )
            )
            return StepResult.succeeded(request.step.step_id, outputs={"topic": topic, "payload": payload, "key": key, "headers": headers}, namespaces={"kafka": {"topic": topic, "payload": payload, "key": key, "headers": headers}})
        if action == "receive":
            timeout_seconds = float(request.step.timeout or 10000) / 1000.0
            expected_correlation = evaluator.evaluate(request.step.correlation_id) if request.step.correlation_id is not None else None

            def predicate(message: KafkaMessage) -> bool:
                if expected_correlation is None:
                    return True
                return message.headers.get("correlationId") == str(expected_correlation) or str(message.payload).find(str(expected_correlation)) >= 0

            message = await asyncio.to_thread(_read_json, bootstrap, topic, spec.group_id, timeout_seconds, predicate)
            await request.services.event_bus.emit(
                ExecutionEvent.create(
                    run_id=request.run_state.run_id,
                    type=KafkaEventType.KAFKA_MESSAGE_RECEIVED,
                    severity=EventSeverity.INFO,
                    workflow_id=request.workflow.workflow_id,
                    step_id=request.step.step_id,
                    attempt=request.attempt_state.attempt,
                    payload=KafkaMessageReceivedPayload(topic=topic, key=message.key, headers=message.headers),
                )
            )
            return StepResult.succeeded(request.step.step_id, outputs={"topic": topic, "payload": message.payload, "key": message.key, "headers": message.headers}, data=message, namespaces={"message": {"payload": message.payload, "headers": message.headers, "topic": topic}, "kafka": {"topic": topic, "payload": message.payload, "key": message.key, "headers": message.headers}})
        raise ArazzoExecutionError(f"Unsupported Kafka action: {action}")


def _bootstrap_servers(spec: KafkaStepSpec, request: StepExecutionRequest) -> str:
    resource_value = request.resources.get(f"kafka.bootstrapServers.{spec.connection or 'default'}")
    if resource_value is not None:
        return str(resource_value)
    runtime_kafka = request.run_state.runtime.get("kafka")
    if isinstance(runtime_kafka, dict):
        connection_config = runtime_kafka.get(spec.connection or "default")
        if isinstance(connection_config, dict):
            env_name = connection_config.get("bootstrapServersEnv") or connection_config.get("bootstrap_servers_env")
            if isinstance(env_name, str) and os.environ.get(env_name):
                return os.environ[env_name]
            bootstrap = connection_config.get("bootstrapServers") or connection_config.get("bootstrap_servers")
            if bootstrap:
                return str(bootstrap)
    env_name = spec.bootstrap_servers_env or "AE_KAFKA_BOOTSTRAP_SERVERS"
    value = os.environ.get(env_name) or spec.bootstrap_servers
    if not value:
        raise ArazzoExecutionError(
            f"Kafka step requires runtime kafka.{spec.connection}.bootstrapServers, "
            f"resource kafka.bootstrapServers.{spec.connection}, {env_name}, or x-ae-kafka.bootstrapServers"
        )
    return str(value)


def _require_confluent():
    try:
        from confluent_kafka import Consumer, Producer  # type: ignore
    except Exception as exc:  # pragma: no cover
        raise ArazzoExecutionError("Kafka steps require confluent-kafka. Install arazzo-exec[kafka] or [all].") from exc
    return Consumer, Producer


def _produce_json(bootstrap: str, topic: str, payload: Any, key: str | None, headers: dict[str, str]) -> None:
    _consumer, Producer = _require_confluent()
    producer = Producer({"bootstrap.servers": bootstrap})
    producer.produce(topic, key=key, value=json.dumps(payload).encode("utf-8"), headers=list(headers.items()))
    producer.flush(10)


def _read_json(bootstrap: str, topic: str, group_id: str, timeout_seconds: float, predicate) -> KafkaMessage:
    Consumer, _producer = _require_confluent()
    consumer = Consumer({"bootstrap.servers": bootstrap, "group.id": group_id, "auto.offset.reset": "earliest", "enable.auto.commit": False})
    consumer.subscribe([topic])
    deadline = time.time() + timeout_seconds
    try:
        while time.time() < deadline:
            msg = consumer.poll(0.5)
            if msg is None or msg.error():
                continue
            payload = json.loads((msg.value() or b"null").decode("utf-8"))
            headers = {k: v.decode("utf-8") if isinstance(v, bytes) else str(v) for k, v in (msg.headers() or [])}
            key = msg.key().decode("utf-8") if msg.key() else None
            message = KafkaMessage(topic=topic, key=key, headers=headers, payload=payload)
            if predicate(message):
                return message
        raise ArazzoExecutionError(f"No matching Kafka message read from topic {topic!r} within {timeout_seconds} seconds")
    finally:
        consumer.close()
