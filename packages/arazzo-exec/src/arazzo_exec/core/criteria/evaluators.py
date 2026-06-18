from __future__ import annotations

import re
from abc import ABC, abstractmethod
from typing import Any

from arazzo_exec.core.ast import Criterion
from arazzo_exec.core.errors import ArazzoExecutionError
from arazzo_exec.core.expressions import ExpressionEvaluator


class CriterionEvaluator(ABC):
    @abstractmethod
    def can_evaluate(self, criterion: Criterion | dict[str, Any]) -> bool:
        raise NotImplementedError

    @abstractmethod
    def evaluate(self, criterion: Criterion | dict[str, Any], evaluator: ExpressionEvaluator) -> bool:
        raise NotImplementedError


class ActualCriterionEvaluator(CriterionEvaluator):
    def can_evaluate(self, criterion: Criterion | dict[str, Any]) -> bool:
        raw = criterion.raw if isinstance(criterion, Criterion) else criterion
        return isinstance(raw, dict) and "actual" in raw

    def evaluate(self, criterion: Criterion | dict[str, Any], evaluator: ExpressionEvaluator) -> bool:
        raw = criterion.raw if isinstance(criterion, Criterion) else criterion
        actual = evaluator.evaluate(raw["actual"])
        if "equals" in raw:
            return actual == evaluator.evaluate(raw["equals"])
        if "notEquals" in raw:
            return actual != evaluator.evaluate(raw["notEquals"])
        if "contains" in raw:
            return evaluator.evaluate(raw["contains"]) in actual
        if "matches" in raw:
            return re.fullmatch(str(evaluator.evaluate(raw["matches"])), str(actual)) is not None
        if raw.get("exists") is True:
            return actual is not None
        if raw.get("isNull") is True:
            return actual is None
        if raw.get("isNotNull") is True:
            return actual is not None
        raise ArazzoExecutionError(f"Unsupported actual criterion: {raw}")


class SimpleCriterionEvaluator(CriterionEvaluator):
    def can_evaluate(self, criterion: Criterion | dict[str, Any]) -> bool:
        raw = criterion.raw if isinstance(criterion, Criterion) else criterion
        return isinstance(raw, dict) and (raw.get("type") == "simple" or str(raw.get("condition", "")).startswith("$statusCode"))

    def evaluate(self, criterion: Criterion | dict[str, Any], evaluator: ExpressionEvaluator) -> bool:
        raw = criterion.raw if isinstance(criterion, Criterion) else criterion
        condition = str(raw.get("condition", "")).strip()
        if condition.startswith("$statusCode"):
            match = re.fullmatch(r"\$statusCode\s*==\s*(\d+)", condition)
            if not match:
                raise ArazzoExecutionError(f"Unsupported status criterion: {condition}")
            return evaluator.get("$statusCode") == int(match.group(1))
        if condition == "$ == 0":
            context = str(raw.get("context", "$job.exitCode"))
            return evaluator.get(context) == 0
        raise ArazzoExecutionError(f"Unsupported simple criterion: {raw}")
