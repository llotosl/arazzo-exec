from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any, Mapping

from arazzo_exec.core.events import ErrorInfo, EventReader, ExecutionEvent


class StepStatus(StrEnum):
    PENDING = "pending"
    RUNNING = "running"
    SUCCEEDED = "succeeded"
    FAILED = "failed"
    SKIPPED = "skipped"


@dataclass(frozen=True, slots=True)
class StepAttemptResult:
    attempt: int
    status: StepStatus
    error: ErrorInfo | None = None
    duration_ms: float | None = None


@dataclass(frozen=True, slots=True)
class AssertionResult:
    name: str
    success: bool
    message: str | None = None


@dataclass(frozen=True, slots=True)
class StepResult:
    step_id: str
    status: StepStatus
    success: bool
    outputs: Mapping[str, Any] = field(default_factory=dict)
    data: object | None = None
    namespaces: Mapping[str, Any] = field(default_factory=dict)
    attempts: tuple[StepAttemptResult, ...] = ()
    error: ErrorInfo | None = None
    duration_ms: float | None = None

    @classmethod
    def succeeded(
        cls,
        step_id: str,
        *,
        outputs: Mapping[str, Any] | None = None,
        data: object | None = None,
        namespaces: Mapping[str, Any] | None = None,
        duration_ms: float | None = None,
    ) -> "StepResult":
        return cls(
            step_id=step_id,
            status=StepStatus.SUCCEEDED,
            success=True,
            outputs=dict(outputs or {}),
            data=data,
            namespaces=dict(namespaces or {}),
            duration_ms=duration_ms,
        )

    @classmethod
    def failed(cls, step_id: str, error: ErrorInfo | str) -> "StepResult":
        error_info = error if isinstance(error, ErrorInfo) else ErrorInfo(type="ExecutionError", message=error)
        return cls(step_id=step_id, status=StepStatus.FAILED, success=False, error=error_info)


@dataclass(frozen=True, slots=True)
class WorkflowResult:
    workflow_id: str
    success: bool
    outputs: Mapping[str, Any] = field(default_factory=dict)
    steps: Mapping[str, StepResult] = field(default_factory=dict)
    events: tuple[ExecutionEvent, ...] = ()
    error: ErrorInfo | None = None

    def event_reader(self) -> EventReader:
        return EventReader(tuple(self.events))

    def to_dict(self) -> dict[str, Any]:
        return {
            "workflowId": self.workflow_id,
            "success": self.success,
            "outputs": dict(self.outputs),
            "steps": {step_id: {"success": result.success, "outputs": dict(result.outputs)} for step_id, result in self.steps.items()},
            "error": None if self.error is None else {"type": self.error.type, "message": self.error.message},
        }
