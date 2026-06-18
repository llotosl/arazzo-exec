from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any, Mapping

from .base import ExtensionBag, SourceLocation, extract_extensions
from .criteria import Criterion
from .parameter import Parameter


class ActionKind(StrEnum):
    SUCCESS = "success"
    FAILURE = "failure"


@dataclass(frozen=True, slots=True)
class Action:
    name: str | None
    type: str
    kind: ActionKind
    workflow_id: str | None = None
    step_id: str | None = None
    retry_after: float | None = None
    retry_limit: int | None = None
    parameters: tuple[Parameter, ...] = ()
    criteria: tuple[Criterion, ...] = ()
    raw: Mapping[str, Any] = field(default_factory=dict)
    extensions: ExtensionBag = field(default_factory=ExtensionBag)
    location: SourceLocation | None = None

    @classmethod
    def from_raw(cls, raw: Mapping[str, Any], *, kind: ActionKind, location: SourceLocation | None = None) -> "Action":
        retry_after_value = raw.get("retryAfter")
        retry_limit_value = raw.get("retryLimit")
        return cls(
            name=str(raw.get("name")) if raw.get("name") is not None else None,
            type=str(raw.get("type", "")),
            kind=kind,
            workflow_id=str(raw.get("workflowId")) if raw.get("workflowId") is not None else None,
            step_id=str(raw.get("stepId")) if raw.get("stepId") is not None else None,
            retry_after=float(retry_after_value) if retry_after_value is not None else None,
            retry_limit=int(retry_limit_value) if retry_limit_value is not None else None,
            parameters=tuple(Parameter.from_raw(item) for item in (raw.get("parameters") or []) if isinstance(item, Mapping)),
            criteria=tuple(Criterion.from_raw(item) for item in (raw.get("criteria") or []) if isinstance(item, Mapping)),
            raw=dict(raw),
            extensions=ExtensionBag(extract_extensions(raw)),
            location=location,
        )


SuccessAction = Action
FailureAction = Action
