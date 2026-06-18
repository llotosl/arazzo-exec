from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

from arazzo_exec.core.ast import ArazzoDocument, Step, Workflow
from arazzo_exec.core.expressions import ExpressionEvaluator

from .state import RunState, StepAttemptState, WorkflowState

if TYPE_CHECKING:  # pragma: no cover
    from arazzo_exec.core.extensions.registry import ExtensionRegistry
    from .planner import PlannedStep
    from .result import StepResult
    from .services import RuntimeServices


@dataclass(frozen=True, slots=True)
class StepExecutionRequest:
    document: ArazzoDocument
    workflow: Workflow
    step: Step
    planned_step: "PlannedStep"
    run_state: RunState
    workflow_state: WorkflowState
    attempt_state: StepAttemptState
    services: "RuntimeServices"
    registry: "ExtensionRegistry"

    @property
    def resolved_operation(self):
        return self.planned_step.resolved_operation

    @property
    def runtime(self) -> dict[str, Any]:
        return dict(self.run_state.runtime)

    @property
    def resources(self):
        return self.run_state.resources

    def evaluator(self, *, current_result: "StepResult | None" = None) -> ExpressionEvaluator:
        return self.services.expression_engine.create_evaluator(self.run_state, current_result=current_result)
