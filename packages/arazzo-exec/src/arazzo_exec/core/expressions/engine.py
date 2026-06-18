from __future__ import annotations

from dataclasses import dataclass, field
from typing import Mapping

from arazzo_exec.core.execution.result import StepResult
from arazzo_exec.core.execution.state import RunState

from .evaluator import ExpressionEvaluator
from .namespaces import ExpressionNamespace


@dataclass(frozen=True, slots=True)
class ExpressionEngine:
    namespaces: Mapping[str, ExpressionNamespace] = field(default_factory=dict)

    def create_evaluator(self, run_state: RunState, *, current_result: StepResult | None = None) -> ExpressionEvaluator:
        return ExpressionEvaluator(run_state=run_state, namespaces=self.namespaces, current_result=current_result)
