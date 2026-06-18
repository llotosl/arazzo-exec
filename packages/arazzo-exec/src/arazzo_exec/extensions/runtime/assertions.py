from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from arazzo_exec.core.errors import ArazzoExecutionError
from arazzo_exec.core.execution import AssertionResult, StepExecutionRequest, StepResult
from arazzo_exec.core.extensions import StepAssertion


class CriteriaAssertion(StepAssertion):
    """Evaluates extension-provided criteria after the primary step result exists.

    This keeps extension criteria outside the core runner while still reusing the
    core CriteriaEngine and expression engine. The spec can be either a list of
    criterion objects or a single criterion object.
    """

    def __init__(self, name: str) -> None:
        self._name = name

    async def assert_after(self, request: StepExecutionRequest, spec: object, result: StepResult) -> AssertionResult:
        criteria = _normalize_criteria(spec)
        if not criteria:
            return AssertionResult(name=self._name, success=True)
        evaluator = request.evaluator(current_result=result)
        try:
            request.services.criteria_engine.assert_criteria(criteria, evaluator)
        except ArazzoExecutionError as exc:
            return AssertionResult(name=self._name, success=False, message=str(exc))
        return AssertionResult(name=self._name, success=True)


def _normalize_criteria(spec: object) -> Sequence[dict[str, Any]]:
    if spec is None:
        return ()
    if isinstance(spec, list):
        return tuple(item for item in spec if isinstance(item, dict))
    if isinstance(spec, tuple):
        return tuple(item for item in spec if isinstance(item, dict))
    if isinstance(spec, dict):
        return (spec,)
    raise ArazzoExecutionError(f"Runtime criteria assertion expected object or list, got {type(spec).__name__}")
