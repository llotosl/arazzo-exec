from __future__ import annotations

import asyncio

from arazzo_exec.core.errors import ArazzoExecutionError
from arazzo_exec.core.execution import StepExecutionRequest, StepResult
from arazzo_exec.core.extensions import StepDecorator, StepExecutorCallable

from .spec import RetrySpec, TimeoutSpec


class TimeoutDecorator(StepDecorator):
    async def execute(self, request: StepExecutionRequest, spec: object, next_executor: StepExecutorCallable) -> StepResult:
        if not isinstance(spec, TimeoutSpec):
            raise ArazzoExecutionError("x-ae-timeout spec did not load as TimeoutSpec")
        max_ms = request.services.security_policy.max_step_timeout_ms
        if max_ms is not None and spec.timeout_seconds * 1000 > max_ms:
            raise ArazzoExecutionError(
                f"Security policy denied step timeout {spec.timeout_seconds * 1000:.0f}ms > max_step_timeout_ms={max_ms}"
            )
        timeout_seconds = spec.timeout_seconds
        max_timeout_ms = request.services.security_policy.max_step_timeout_ms
        if max_timeout_ms is not None:
            timeout_seconds = min(timeout_seconds, float(max_timeout_ms) / 1000.0)
        try:
            return await asyncio.wait_for(next_executor(request), timeout=timeout_seconds)
        except asyncio.TimeoutError as exc:
            raise ArazzoExecutionError(f"Step timed out after {timeout_seconds:.3f}s") from exc


class RetryDecorator(StepDecorator):
    async def execute(self, request: StepExecutionRequest, spec: object, next_executor: StepExecutorCallable) -> StepResult:
        if not isinstance(spec, RetrySpec):
            raise ArazzoExecutionError("x-ae-retry spec did not load as RetrySpec")
        last_error: Exception | None = None
        attempts = max(1, int(spec.limit) + 1)
        for index in range(attempts):
            try:
                result = await next_executor(request)
                if result.success:
                    return result
                last_error = ArazzoExecutionError(result.error.message if result.error else f"Step failed: {request.step.step_id}")
            except Exception as exc:  # noqa: BLE001 - decorators intentionally retry arbitrary executor errors.
                last_error = exc
            if index < attempts - 1 and spec.delay_ms > 0:
                await asyncio.sleep(spec.delay_ms / 1000.0)
        if isinstance(last_error, Exception):
            raise last_error
        raise ArazzoExecutionError(f"Step failed after {attempts} attempts: {request.step.step_id}")
