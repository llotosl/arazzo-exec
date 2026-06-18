from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Mapping


@dataclass(frozen=True, slots=True)
class EmptyPayload:
    pass


@dataclass(frozen=True, slots=True)
class RunStartedPayload:
    workflow_id: str
    input_keys: tuple[str, ...]
    parallel: bool


@dataclass(frozen=True, slots=True)
class RunCompletedPayload:
    workflow_id: str
    success: bool
    output_keys: tuple[str, ...]
    duration_ms: float | None = None


@dataclass(frozen=True, slots=True)
class WorkflowStartedPayload:
    workflow_id: str
    step_count: int


@dataclass(frozen=True, slots=True)
class WorkflowCompletedPayload:
    workflow_id: str
    success: bool
    output_keys: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class StepScheduledPayload:
    step_id: str
    dependency_ids: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class StepStartedPayload:
    step_id: str
    executor_name: str
    attempt: int


@dataclass(frozen=True, slots=True)
class StepCompletedPayload:
    step_id: str
    success: bool
    output_keys: tuple[str, ...]
    duration_ms: float | None = None


@dataclass(frozen=True, slots=True)
class StepFailedPayload:
    step_id: str
    error_type: str
    error_message: str
    attempt: int


@dataclass(frozen=True, slots=True)
class OperationResolutionStartedPayload:
    step_id: str
    source_name: str | None
    reference_kind: str
    reference_value: str


@dataclass(frozen=True, slots=True)
class OperationResolvedPayload:
    step_id: str
    resolver_name: str
    source_name: str
    source_type: str
    operation_kind: str
    operation_key: str | None = None


@dataclass(frozen=True, slots=True)
class OperationResolutionFailedPayload:
    step_id: str
    source_name: str | None
    error_type: str
    error_message: str


@dataclass(frozen=True, slots=True)
class ExecutorSelectedPayload:
    step_id: str
    executor_name: str
    selector: str


@dataclass(frozen=True, slots=True)
class AssertionPayload:
    name: str
    success: bool
    message: str | None = None


@dataclass(frozen=True, slots=True)
class HttpRequestPayload:
    method: str
    url: str
    headers: Mapping[str, str] = field(default_factory=dict)
    body_size: int | None = None


@dataclass(frozen=True, slots=True)
class HttpResponsePayload:
    status_code: int
    headers: Mapping[str, str] = field(default_factory=dict)
    body_size: int | None = None
    duration_ms: float | None = None


@dataclass(frozen=True, slots=True)
class ExtensionPayload:
    extension_name: str
    key: str
    message: str | None = None


@dataclass(frozen=True, slots=True)
class GenericPayload:
    values: Mapping[str, Any] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class ActionSelectedPayload:
    action_type: str
    action_name: str | None
    decision_type: str
    target_step_id: str | None = None
    target_workflow_id: str | None = None


@dataclass(frozen=True, slots=True)
class ActionGotoPayload:
    action_name: str | None
    target_step_id: str | None = None
    target_workflow_id: str | None = None


@dataclass(frozen=True, slots=True)
class ActionRetryPayload:
    action_name: str | None
    retry_after_seconds: float | None
    attempt: int


@dataclass(frozen=True, slots=True)
class ActionEndPayload:
    action_name: str | None
    failed: bool


@dataclass(frozen=True, slots=True)
class ResourceLifecyclePayload:
    resource_name: str
    resource_type: str
    error_type: str | None = None
    error_message: str | None = None


@dataclass(frozen=True, slots=True)
class SecurityDecisionPayload:
    decision: str
    reason: str | None = None
    url: str | None = None
    method: str | None = None


@dataclass(frozen=True, slots=True)
class SecurityDeniedPayload:
    reason: str
    target: str | None = None
    policy_field: str | None = None
