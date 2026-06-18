from __future__ import annotations

from arazzo_exec.core.errors import ArazzoExecutionError
from arazzo_exec.core.execution.request import StepExecutionRequest
from arazzo_exec.core.execution.result import StepResult
from arazzo_exec.core.extensions import StepExecutor


class UnsupportedAsyncApiStepExecutor(StepExecutor):
    async def execute(self, request: StepExecutionRequest, spec: object | None) -> StepResult:
        raise ArazzoExecutionError("AsyncAPI executor is registered through extensions such as kafka or in-memory asyncapi")
