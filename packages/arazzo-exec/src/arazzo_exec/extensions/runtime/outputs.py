from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from arazzo_exec.core.errors import ArazzoExecutionError
from arazzo_exec.core.execution import StepExecutionRequest, StepResult
from arazzo_exec.core.extensions import OutputMapper


class ExpressionOutputMapper(OutputMapper):
    """Maps expression dictionaries into step outputs via x-ae-outputs."""

    async def map_outputs(self, request: StepExecutionRequest, spec: object, result: StepResult) -> Mapping[str, Any]:
        if spec is None:
            return {}
        if not isinstance(spec, Mapping):
            raise ArazzoExecutionError(f"x-ae-outputs must be an object, got {type(spec).__name__}")
        evaluator = request.evaluator(current_result=result)
        return {str(name): evaluator.evaluate(expression) for name, expression in spec.items()}
