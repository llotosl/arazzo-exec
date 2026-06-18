from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from arazzo_exec.core.errors import ArazzoExecutionError
from arazzo_exec.core.events import EventSeverity, ExecutionEvent
from arazzo_exec.core.execution import StepExecutionRequest, StepResult
from arazzo_exec.core.extensions import StepExecutor
from arazzo_exec.core.operations import AsyncApiOperationMetadata

from .broker import AsyncApiMessage, InMemoryAsyncApiBroker
from .events import AsyncApiEventType, AsyncApiMessageReceivedPayload, AsyncApiMessageSentPayload


@dataclass(slots=True)
class InMemoryAsyncApiStepExecutor(StepExecutor):
    broker: InMemoryAsyncApiBroker

    async def execute(self, request: StepExecutionRequest, spec: object | None) -> StepResult:
        operation = request.planned_step.resolved_operation
        if operation is None or operation.kind not in {"asyncapi.operation", "asyncapi.channel"}:
            raise ArazzoExecutionError("In-memory AsyncAPI executor requires a resolved AsyncAPI operation")
        metadata = operation.metadata
        if not isinstance(metadata, AsyncApiOperationMetadata):
            raise ArazzoExecutionError("Resolved AsyncAPI operation has invalid metadata")
        action = (request.step.action or metadata.action or "receive").lower()
        channel = metadata.channel_address or metadata.channel_key or operation.operation_key
        if not channel:
            raise ArazzoExecutionError(f"Could not resolve AsyncAPI channel for step {request.step.step_id}")
        evaluator = request.evaluator()
        if action == "send":
            payload = evaluator.evaluate(request.step.request_body.payload if request.step.request_body is not None else {})
            headers = _headers_from_step(request)
            correlation_id = evaluator.evaluate(request.step.correlation_id) if request.step.correlation_id is not None else headers.get("correlationId")
            message = AsyncApiMessage(channel=channel, payload=payload, headers=headers, correlation_id=correlation_id)
            await self.broker.send(message)
            await request.services.event_bus.emit(
                ExecutionEvent.create(
                    run_id=request.run_state.run_id,
                    type=AsyncApiEventType.MESSAGE_SENT,
                    severity=EventSeverity.INFO,
                    workflow_id=request.workflow.workflow_id,
                    step_id=request.step.step_id,
                    attempt=request.attempt_state.attempt,
                    payload=AsyncApiMessageSentPayload(source_name=operation.source_name, channel=channel, action=action, headers=headers),
                )
            )
            return StepResult.succeeded(
                request.step.step_id,
                outputs={"channel": channel, "payload": payload, "headers": headers},
                data=message,
                namespaces={"message": {"payload": payload, "headers": headers, "topic": channel, "channel": channel}},
            )
        if action == "receive":
            timeout_seconds = float(request.step.timeout or 10000) / 1000.0
            expected_correlation = evaluator.evaluate(request.step.correlation_id) if request.step.correlation_id is not None else None

            def predicate(message: AsyncApiMessage) -> bool:
                if expected_correlation is None:
                    return True
                return message.correlation_id == expected_correlation or message.headers.get("correlationId") == expected_correlation

            try:
                message = await self.broker.receive(channel, timeout_seconds=timeout_seconds, predicate=predicate)
            except TimeoutError as exc:
                raise ArazzoExecutionError(str(exc)) from exc
            await request.services.event_bus.emit(
                ExecutionEvent.create(
                    run_id=request.run_state.run_id,
                    type=AsyncApiEventType.MESSAGE_RECEIVED,
                    severity=EventSeverity.INFO,
                    workflow_id=request.workflow.workflow_id,
                    step_id=request.step.step_id,
                    attempt=request.attempt_state.attempt,
                    payload=AsyncApiMessageReceivedPayload(source_name=operation.source_name, channel=channel, action=action, headers=message.headers),
                )
            )
            return StepResult.succeeded(
                request.step.step_id,
                outputs={"channel": channel, "payload": message.payload, "headers": message.headers},
                data=message,
                namespaces={"message": {"payload": message.payload, "headers": message.headers, "topic": channel, "channel": channel}},
            )
        raise ArazzoExecutionError(f"Unsupported AsyncAPI action: {action!r}")


def _headers_from_step(request: StepExecutionRequest) -> dict[str, Any]:
    evaluator = request.evaluator()
    headers: dict[str, Any] = {}
    for parameter in request.step.parameters:
        if parameter.location == "header":
            headers[parameter.name] = evaluator.evaluate(parameter.value)
    return headers
