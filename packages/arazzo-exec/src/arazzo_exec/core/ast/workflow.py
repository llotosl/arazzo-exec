from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Mapping

from .action import Action, ActionKind
from .base import ExtensionBag, SourceLocation, extract_extensions
from .parameter import Parameter
from .step import Step


@dataclass(frozen=True, slots=True)
class Workflow:
    workflow_id: str
    summary: str | None = None
    description: str | None = None
    inputs: Mapping[str, Any] | None = None
    depends_on: tuple[str, ...] = ()
    parameters: tuple[Parameter, ...] = ()
    steps: tuple[Step, ...] = ()
    success_actions: tuple[Action, ...] = ()
    failure_actions: tuple[Action, ...] = ()
    outputs: Mapping[str, Any] = field(default_factory=dict)
    raw: Mapping[str, Any] = field(default_factory=dict)
    extensions: ExtensionBag = field(default_factory=ExtensionBag)
    location: SourceLocation | None = None

    @classmethod
    def from_raw(cls, raw: Mapping[str, Any], *, location: SourceLocation | None = None) -> "Workflow":
        return cls(
            workflow_id=str(raw.get("workflowId", "")),
            summary=str(raw.get("summary")) if raw.get("summary") is not None else None,
            description=str(raw.get("description")) if raw.get("description") is not None else None,
            inputs=dict(raw.get("inputs")) if isinstance(raw.get("inputs"), Mapping) else None,
            depends_on=tuple(str(item) for item in (raw.get("dependsOn") or [])),
            parameters=tuple(Parameter.from_raw(item) for item in (raw.get("parameters") or []) if isinstance(item, Mapping)),
            steps=tuple(Step.from_raw(item) for item in (raw.get("steps") or []) if isinstance(item, Mapping)),
            success_actions=tuple(Action.from_raw(item, kind=ActionKind.SUCCESS) for item in (raw.get("successActions") or []) if isinstance(item, Mapping)),
            failure_actions=tuple(Action.from_raw(item, kind=ActionKind.FAILURE) for item in (raw.get("failureActions") or []) if isinstance(item, Mapping)),
            outputs=dict(raw.get("outputs") or {}),
            raw=dict(raw),
            extensions=ExtensionBag(extract_extensions(raw)),
            location=location,
        )

    def step_by_id(self, step_id: str) -> Step:
        for step in self.steps:
            if step.step_id == step_id:
                return step
        raise KeyError(f"Step not found: {step_id}")
