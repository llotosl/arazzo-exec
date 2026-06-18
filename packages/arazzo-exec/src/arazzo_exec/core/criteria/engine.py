from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Sequence

from arazzo_exec.core.ast import Criterion
from arazzo_exec.core.errors import ArazzoExecutionError
from arazzo_exec.core.expressions import ExpressionEvaluator

from .evaluators import ActualCriterionEvaluator, CriterionEvaluator, SimpleCriterionEvaluator


@dataclass(frozen=True, slots=True)
class CriteriaEngine:
    evaluators: Sequence[CriterionEvaluator] = field(default_factory=lambda: (ActualCriterionEvaluator(), SimpleCriterionEvaluator()))

    def assert_criteria(self, criteria: Sequence[Criterion | dict[str, Any]], evaluator: ExpressionEvaluator) -> None:
        for criterion in criteria:
            for candidate in self.evaluators:
                if candidate.can_evaluate(criterion):
                    if not candidate.evaluate(criterion, evaluator):
                        raw = criterion.raw if isinstance(criterion, Criterion) else criterion
                        raise ArazzoExecutionError(f"Criterion failed: {raw}")
                    break
            else:
                raw = criterion.raw if isinstance(criterion, Criterion) else criterion
                raise ArazzoExecutionError(f"Unsupported criterion: {raw}")
