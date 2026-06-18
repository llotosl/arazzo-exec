from __future__ import annotations

from dataclasses import dataclass, replace
from typing import Any, Mapping

from .event import ExecutionEvent
from .processor import EventProcessor


@dataclass(frozen=True, slots=True)
class RedactionPolicy:
    secret_header_names: tuple[str, ...] = ("authorization", "x-api-key", "cookie", "set-cookie")
    replacement: str = "****"


@dataclass(frozen=True, slots=True)
class RedactionEventProcessor(EventProcessor):
    policy: RedactionPolicy = RedactionPolicy()

    def process(self, event: ExecutionEvent) -> ExecutionEvent:
        payload = _redact(event.payload, self.policy)
        return replace(event, payload=payload)


def _redact(value: Any, policy: RedactionPolicy) -> Any:
    if isinstance(value, Mapping):
        result: dict[Any, Any] = {}
        for key, item in value.items():
            if str(key).lower() in policy.secret_header_names:
                result[key] = policy.replacement
            else:
                result[key] = _redact(item, policy)
        return result
    if hasattr(value, "__dataclass_fields__"):
        updates: dict[str, Any] = {}
        for name in value.__dataclass_fields__:  # type: ignore[attr-defined]
            updates[name] = _redact(getattr(value, name), policy)
        return replace(value, **updates)
    if isinstance(value, tuple):
        return tuple(_redact(item, policy) for item in value)
    if isinstance(value, list):
        return [_redact(item, policy) for item in value]
    return value
