from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any, Mapping

from arazzo_exec.core.execution.result import StepResult
from arazzo_exec.core.execution.state import RunState

from .namespaces import ExpressionNamespace, MappingExpressionNamespace, deep_get, json_pointer


@dataclass(frozen=True, slots=True)
class ExpressionEvaluator:
    run_state: RunState
    namespaces: Mapping[str, ExpressionNamespace]
    current_result: StepResult | None = None

    def evaluate(self, value: Any) -> Any:
        if isinstance(value, str):
            if value.startswith("$"):
                return self.get(value)
            return self.substitute_inline(value)
        if isinstance(value, list):
            return [self.evaluate(item) for item in value]
        if isinstance(value, dict):
            return {key: self.evaluate(item) for key, item in value.items()}
        return value

    def get(self, expression: str) -> Any:
        if expression == "$inputs":
            return self.run_state.inputs
        if expression.startswith("$inputs."):
            return deep_get(self.run_state.inputs, expression[len("$inputs."):].split("."))
        if expression == "$steps":
            return self.run_state.step_results
        if expression.startswith("$steps."):
            rest = expression[len("$steps."):]
            step_id, _, suffix = rest.partition(".")
            result = self.run_state.step_results[step_id]
            if suffix == "outputs":
                return result.outputs
            if suffix.startswith("outputs."):
                return deep_get(result.outputs, suffix[len("outputs."):].split("."))
            return deep_get(result, suffix.split("."))
        if expression == "$statusCode":
            return self._current_namespace_value("response", "statusCode")
        if expression.startswith("$response.body#"):
            response = self._current_namespace("response")
            return json_pointer(response.get("body"), expression[len("$response.body#"):])
        if expression == "$response.body":
            return self._current_namespace_value("response", "body")
        if expression.startswith("$response.body."):
            return deep_get(self._current_namespace_value("response", "body"), expression[len("$response.body."):].split("."))
        if expression.startswith("$message.payload#"):
            message = self._current_namespace("message")
            return json_pointer(message.get("payload"), expression[len("$message.payload#"):])
        if expression == "$message.payload":
            return self._current_namespace_value("message", "payload")
        if expression.startswith("$message.payload."):
            return deep_get(self._current_namespace_value("message", "payload"), expression[len("$message.payload."):].split("."))
        root, suffix = _split_root(expression)
        namespace = self._namespace(root)
        if namespace is not None:
            return namespace.resolve(suffix, self)
        return expression

    def substitute_inline(self, text: str) -> str:
        def replace(match: re.Match[str]) -> str:
            return str(self.get(match.group(1)))
        return re.sub(r"\{([^{}]+)\}", replace, text)

    def _namespace(self, root: str) -> ExpressionNamespace | None:
        if self.current_result is not None and root in self.current_result.namespaces:
            return MappingExpressionNamespace(root, self.current_result.namespaces[root])
        return self.namespaces.get(root)

    def _current_namespace(self, name: str) -> dict[str, Any]:
        if self.current_result is None:
            return {}
        value = self.current_result.namespaces.get(name, {})
        return value if isinstance(value, dict) else {}

    def _current_namespace_value(self, namespace_name: str, key: str) -> Any:
        return self._current_namespace(namespace_name).get(key)


def _split_root(expression: str) -> tuple[str, str]:
    rest = expression[1:] if expression.startswith("$") else expression
    root, separator, suffix = rest.partition(".")
    return root, separator + suffix if separator else ""
