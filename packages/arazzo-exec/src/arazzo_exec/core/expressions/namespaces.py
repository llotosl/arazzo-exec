from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any


class ExpressionNamespace(ABC):
    @property
    @abstractmethod
    def name(self) -> str:
        raise NotImplementedError

    @abstractmethod
    def resolve(self, suffix: str, evaluator: "ExpressionEvaluator") -> Any:
        raise NotImplementedError


class MappingExpressionNamespace(ExpressionNamespace):
    def __init__(self, name: str, value: Any) -> None:
        self._name = name
        self._value = value

    @property
    def name(self) -> str:
        return self._name

    def resolve(self, suffix: str, evaluator: "ExpressionEvaluator") -> Any:
        if suffix in {"", "."}:
            return self._value
        return deep_get(self._value, suffix.lstrip(".").split("."))


def deep_get(data: Any, keys: list[str]) -> Any:
    current = data
    for key in keys:
        if key == "":
            continue
        if isinstance(current, dict):
            current = current[key]
        elif isinstance(current, (list, tuple)) and key.isdigit():
            current = current[int(key)]
        else:
            current = getattr(current, key)
    return current


def json_pointer(data: Any, pointer: str) -> Any:
    if pointer in {"", "/"}:
        return data
    current = data
    for part in pointer.strip("/").split("/"):
        part = part.replace("~1", "/").replace("~0", "~")
        if isinstance(current, list):
            current = current[int(part)]
        else:
            current = current[part]
    return current


from typing import TYPE_CHECKING
if TYPE_CHECKING:  # pragma: no cover
    from .evaluator import ExpressionEvaluator
