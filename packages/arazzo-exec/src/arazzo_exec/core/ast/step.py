from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Mapping

from .action import Action, ActionKind
from .base import ExtensionBag, SourceLocation, extract_extensions
from .criteria import Criterion
from .parameter import Parameter, RequestBody


@dataclass(frozen=True, slots=True)
class Step:
    step_id: str
    description: str | None = None
    operation_id: str | None = None
    operation_path: str | None = None
    channel_path: str | None = None
    workflow_id: str | None = None
    action: str | None = None
    correlation_id: Any | None = None
    timeout: int | None = None
    depends_on: tuple[str, ...] = ()
    parameters: tuple[Parameter, ...] = ()
    request_body: RequestBody | None = None
    success_criteria: tuple[Criterion, ...] = ()
    on_success: tuple[Action, ...] = ()
    on_failure: tuple[Action, ...] = ()
    outputs: Mapping[str, Any] = field(default_factory=dict)
    raw: Mapping[str, Any] = field(default_factory=dict)
    extensions: ExtensionBag = field(default_factory=ExtensionBag)
    location: SourceLocation | None = None

    @classmethod
    def from_raw(cls, raw: Mapping[str, Any], *, location: SourceLocation | None = None) -> "Step":
        timeout_value = raw.get("timeout") or raw.get("timeoutMs")
        return cls(
            step_id=str(raw.get("stepId", "")),
            description=str(raw.get("description")) if raw.get("description") is not None else None,
            operation_id=str(raw.get("operationId")) if raw.get("operationId") is not None else None,
            operation_path=str(raw.get("operationPath")) if raw.get("operationPath") is not None else None,
            channel_path=str(raw.get("channelPath")) if raw.get("channelPath") is not None else None,
            workflow_id=str(raw.get("workflowId")) if raw.get("workflowId") is not None else None,
            action=str(raw.get("action")) if raw.get("action") is not None else None,
            correlation_id=raw.get("correlationId"),
            timeout=int(timeout_value) if timeout_value is not None else None,
            depends_on=tuple(str(item) for item in (raw.get("dependsOn") or [])),
            parameters=tuple(Parameter.from_raw(item) for item in (raw.get("parameters") or []) if isinstance(item, Mapping)),
            request_body=RequestBody.from_raw(raw.get("requestBody")),
            success_criteria=tuple(Criterion.from_raw(item) for item in (raw.get("successCriteria") or []) if isinstance(item, Mapping)),
            on_success=tuple(Action.from_raw(item, kind=ActionKind.SUCCESS) for item in (raw.get("onSuccess") or []) if isinstance(item, Mapping)),
            on_failure=tuple(Action.from_raw(item, kind=ActionKind.FAILURE) for item in (raw.get("onFailure") or []) if isinstance(item, Mapping)),
            outputs=dict(raw.get("outputs") or {}),
            raw=dict(raw),
            extensions=ExtensionBag(extract_extensions(raw)),
            location=location,
        )

    @property
    def executor_override(self) -> str | None:
        override = self.extensions.get("x-ae-executor")
        if isinstance(override, str):
            return override
        if isinstance(override, Mapping) and isinstance(override.get("name"), str):
            return str(override["name"])
        return None
    @property
    def operation_resolver_override(self) -> str | None:
        override = self.extensions.get("x-ae-operationResolver")
        if isinstance(override, str):
            return override
        if isinstance(override, Mapping) and isinstance(override.get("name"), str):
            return str(override["name"])
        return None
