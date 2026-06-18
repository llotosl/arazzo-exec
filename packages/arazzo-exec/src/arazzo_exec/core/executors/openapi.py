from __future__ import annotations

import os
from time import perf_counter
from typing import Any, Mapping

import httpx

from arazzo_exec.core.auth import AuthRequest
from arazzo_exec.core.errors import ArazzoExecutionError
from arazzo_exec.core.events import (
    CoreEventType,
    EventSeverity,
    ExecutionEvent,
    HttpRequestPayload,
    HttpResponsePayload,
    SecurityDecisionPayload,
)
from arazzo_exec.core.execution.request import StepExecutionRequest
from arazzo_exec.core.execution.result import StepResult
from arazzo_exec.core.extensions import StepExecutor
from arazzo_exec.core.operations import OpenApiHttpOperationMetadata, ResolvedOperation
from arazzo_exec.core.security import url_policy_error


class OpenApiHttpStepExecutor(StepExecutor):
    async def execute(self, request: StepExecutionRequest, spec: object | None) -> StepResult:
        operation = _resolved_openapi_operation(request)
        metadata = operation.metadata
        if not isinstance(metadata, OpenApiHttpOperationMetadata):
            raise ArazzoExecutionError("Resolved OpenAPI operation has invalid metadata")
        if not isinstance(operation.raw_operation, Mapping):
            raise ArazzoExecutionError("Resolved OpenAPI operation raw_operation is not an object")
        raw_operation = dict(operation.raw_operation)
        base_url = _base_url_for_operation(request, operation, metadata)
        if not base_url:
            raise ArazzoExecutionError("HTTP steps require runtime baseUrl/baseUrls, AE_BASE_URL, or OpenAPI servers[0].url")
        evaluator = request.evaluator()
        headers: dict[str, str] = {}
        auth_request = AuthRequest(
            source_name=operation.source_name,
            source_type=operation.source_type,
            operation_id=metadata.operation_id,
            operation=raw_operation,
            step_id=request.step.step_id,
            runtime=request.run_state.runtime,
            security=metadata.security,
        )
        for provider in request.registry.auth_providers:
            headers.update(await provider.headers_for(auth_request))
        query: dict[str, Any] = {}
        path = metadata.path or ""
        for parameter in request.step.parameters:
            value = evaluator.evaluate(parameter.value)
            if parameter.location == "path":
                path = path.replace("{" + parameter.name + "}", str(value))
            elif parameter.location == "header":
                headers[parameter.name] = str(value)
            elif parameter.location == "query":
                query[parameter.name] = value
        body = None
        if request.step.request_body is not None:
            body = evaluator.evaluate(request.step.request_body.payload)
            if request.step.request_body.content_type:
                headers.setdefault("Content-Type", request.step.request_body.content_type)
        url = base_url.rstrip("/") + path
        method = metadata.method.upper()
        policy_error = url_policy_error(url, request.services.security_policy, method=method)
        if policy_error is not None:
            await request.services.event_bus.emit(
                ExecutionEvent.create(
                    run_id=request.run_state.run_id,
                    type=CoreEventType.SECURITY_DENIED,
                    severity=EventSeverity.ERROR,
                    workflow_id=request.workflow.workflow_id,
                    step_id=request.step.step_id,
                    attempt=request.attempt_state.attempt,
                    payload=SecurityDecisionPayload(decision="denied", reason=policy_error, url=url, method=method),
                )
            )
            raise ArazzoExecutionError(f"Security policy denied HTTP request: {policy_error}")
        await request.services.event_bus.emit(
            ExecutionEvent.create(
                run_id=request.run_state.run_id,
                type=CoreEventType.HTTP_REQUEST,
                severity=EventSeverity.INFO,
                workflow_id=request.workflow.workflow_id,
                step_id=request.step.step_id,
                attempt=request.attempt_state.attempt,
                payload=HttpRequestPayload(method=method, url=url, headers=headers, body_size=_body_size(body)),
            )
        )
        if request.services.security_policy.dry_run:
            await request.services.event_bus.emit(
                ExecutionEvent.create(
                    run_id=request.run_state.run_id,
                    type=CoreEventType.SECURITY_DRY_RUN,
                    severity=EventSeverity.INFO,
                    workflow_id=request.workflow.workflow_id,
                    step_id=request.step.step_id,
                    attempt=request.attempt_state.attempt,
                    payload=SecurityDecisionPayload(decision="dry_run", reason="HTTP request was not sent", url=url, method=method),
                )
            )
            return StepResult.succeeded(
                request.step.step_id,
                outputs={"dryRun": True, "method": method, "url": url, "query": query, "bodySize": _body_size(body), "headerNames": tuple(sorted(headers.keys()))},
                data={"dryRun": True, "method": method, "url": url, "query": query, "body": body},
                namespaces={"response": {"statusCode": 0, "body": {"dryRun": True}, "headers": {}}},
            )
        timeout = _http_timeout_seconds(request)
        started = perf_counter()
        async with httpx.AsyncClient(timeout=timeout) as client:
            response = await client.request(method, url, headers=headers, params=query, json=body)
        duration_ms = (perf_counter() - started) * 1000
        if request.services.security_policy.max_response_bytes is not None and len(response.content) > request.services.security_policy.max_response_bytes:
            raise ArazzoExecutionError(
                f"HTTP response exceeds security.maxResponseBytes: {len(response.content)} > {request.services.security_policy.max_response_bytes}"
            )
        try:
            response_body: Any = response.json()
        except Exception:
            response_body = response.text
        await request.services.event_bus.emit(
            ExecutionEvent.create(
                run_id=request.run_state.run_id,
                type=CoreEventType.HTTP_RESPONSE,
                severity=EventSeverity.INFO,
                workflow_id=request.workflow.workflow_id,
                step_id=request.step.step_id,
                attempt=request.attempt_state.attempt,
                payload=HttpResponsePayload(status_code=response.status_code, headers=dict(response.headers), body_size=len(response.content), duration_ms=duration_ms),
            )
        )
        return StepResult.succeeded(
            request.step.step_id,
            data=response_body,
            namespaces={"response": {"statusCode": response.status_code, "body": response_body, "headers": dict(response.headers)}},
        )


def _resolved_openapi_operation(request: StepExecutionRequest) -> ResolvedOperation:
    operation = request.planned_step.resolved_operation
    if operation is None:
        raise ArazzoExecutionError("OpenAPI executor requires a resolved operation")
    if operation.kind != "openapi.http":
        raise ArazzoExecutionError(f"OpenAPI executor expected openapi.http operation, got {operation.kind!r}")
    return operation


def _base_url_for_operation(request: StepExecutionRequest, operation: ResolvedOperation, metadata: OpenApiHttpOperationMetadata) -> str:
    runtime = request.run_state.runtime
    base_urls = runtime.get("baseUrls")
    if isinstance(base_urls, Mapping):
        value = base_urls.get(operation.source_name)
        if value:
            return str(value)
    base_url = runtime.get("baseUrl") or os.environ.get("AE_BASE_URL") or metadata.base_url or ""
    return str(base_url)


def _http_timeout_seconds(request: StepExecutionRequest) -> float:
    runtime_timeout = request.run_state.runtime.get("httpTimeout")
    if runtime_timeout is not None:
        return float(runtime_timeout)
    max_step_timeout_ms = request.services.security_policy.max_step_timeout_ms
    if max_step_timeout_ms is not None:
        return float(max_step_timeout_ms) / 1000.0
    return 30.0


def _body_size(body: Any) -> int | None:
    if body is None:
        return None
    try:
        return len(str(body).encode("utf-8"))
    except Exception:
        return None
