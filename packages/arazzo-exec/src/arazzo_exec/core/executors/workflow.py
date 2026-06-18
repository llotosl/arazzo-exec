from __future__ import annotations

from typing import Any

from arazzo_exec.core.errors import ArazzoExecutionError
from arazzo_exec.core.execution.request import StepExecutionRequest
from arazzo_exec.core.execution.result import StepResult
from arazzo_exec.core.extensions import StepExecutor


class NestedWorkflowStepExecutor(StepExecutor):
    async def execute(self, request: StepExecutionRequest, spec: object | None) -> StepResult:
        if not request.step.workflow_id:
            raise ArazzoExecutionError("Nested workflow executor requires workflowId")
        evaluator = request.evaluator()
        inputs: dict[str, Any] = {}
        extension_inputs = request.step.extensions.get("x-ae-inputs")
        if isinstance(extension_inputs, dict):
            inputs.update(evaluator.evaluate(extension_inputs))
        for parameter in request.step.parameters:
            inputs[parameter.name] = evaluator.evaluate(parameter.value)
        if request.step.request_body is not None:
            body = evaluator.evaluate(request.step.request_body.payload)
            if isinstance(body, dict):
                inputs.update(body)
            else:
                inputs["payload"] = body
        from arazzo_exec.core.execution.runner import AsyncArazzoRunner

        child = AsyncArazzoRunner(
            request.document,
            registry=request.registry,
            services=request.services,
        )
        result = await child.run(
            request.step.workflow_id,
            inputs=inputs,
            runtime=dict(request.run_state.runtime),
            parallel=bool(request.run_state.runtime.get("parallel", False)),
            raise_on_error=False,
        )
        if not result.success:
            message = result.error.message if result.error else f"Nested workflow failed: {request.step.workflow_id}"
            raise ArazzoExecutionError(message)
        return StepResult.succeeded(
            request.step.step_id,
            outputs=dict(result.outputs),
            data=result,
            namespaces={"workflow": {"outputs": dict(result.outputs), "workflowId": request.step.workflow_id}},
        )


# Kept as an alias for downstream imports that used the v2 foundation class name.
UnsupportedNestedWorkflowExecutor = NestedWorkflowStepExecutor
