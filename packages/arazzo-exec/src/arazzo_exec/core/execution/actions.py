from __future__ import annotations

import asyncio
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any, Mapping, Sequence

from arazzo_exec.core.ast import Action
from arazzo_exec.core.errors import ArazzoExecutionError
from arazzo_exec.core.events import CoreEventType, EventSeverity, ExecutionEvent
from arazzo_exec.core.events.payloads import ActionEndPayload, ActionGotoPayload, ActionRetryPayload, ActionSelectedPayload


class ActionDecisionType(StrEnum):
    CONTINUE = "continue"
    END = "end"
    GOTO_STEP = "goto_step"
    RETRY_STEP = "retry_step"
    CALL_WORKFLOW = "call_workflow"
    FAIL_WORKFLOW = "fail_workflow"


@dataclass(frozen=True, slots=True)
class ActionDecision:
    type: ActionDecisionType
    target_step_id: str | None = None
    target_workflow_id: str | None = None
    parameters: Mapping[str, Any] = field(default_factory=dict)
    retry_after_seconds: float | None = None
    action_name: str | None = None

    @classmethod
    def continue_(cls) -> "ActionDecision":
        return cls(type=ActionDecisionType.CONTINUE)


@dataclass(frozen=True, slots=True)
class ActionRequest:
    execution_request: "StepExecutionRequest"
    action: Action
    failed: bool
    attempt: int


class ActionHandler(ABC):
    @abstractmethod
    def supports(self, action: Action) -> bool:
        raise NotImplementedError

    @abstractmethod
    async def handle(self, request: ActionRequest) -> ActionDecision:
        raise NotImplementedError


class EndActionHandler(ActionHandler):
    def supports(self, action: Action) -> bool:
        return action.type == "end"

    async def handle(self, request: ActionRequest) -> ActionDecision:
        return ActionDecision(
            type=ActionDecisionType.FAIL_WORKFLOW if request.failed else ActionDecisionType.END,
            action_name=request.action.name,
        )


class GotoActionHandler(ActionHandler):
    def supports(self, action: Action) -> bool:
        return action.type == "goto"

    async def handle(self, request: ActionRequest) -> ActionDecision:
        if request.action.workflow_id and not request.action.step_id:
            return ActionDecision(
                type=ActionDecisionType.CALL_WORKFLOW,
                target_workflow_id=request.action.workflow_id,
                action_name=request.action.name,
            )
        if not request.action.step_id:
            raise ArazzoExecutionError("goto action requires stepId unless workflowId-only call is used")
        return ActionDecision(
            type=ActionDecisionType.GOTO_STEP,
            target_step_id=request.action.step_id,
            target_workflow_id=request.action.workflow_id,
            action_name=request.action.name,
        )


class RetryActionHandler(ActionHandler):
    def supports(self, action: Action) -> bool:
        return action.type == "retry"

    async def handle(self, request: ActionRequest) -> ActionDecision:
        retry_limit = request.action.retry_limit
        if retry_limit is not None and request.attempt > retry_limit:
            return ActionDecision(type=ActionDecisionType.FAIL_WORKFLOW, action_name=request.action.name)
        return ActionDecision(
            type=ActionDecisionType.RETRY_STEP,
            target_step_id=request.execution_request.step.step_id,
            retry_after_seconds=request.action.retry_after,
            action_name=request.action.name,
        )


@dataclass(frozen=True, slots=True)
class ActionEngine:
    handlers: Sequence[ActionHandler] = field(default_factory=lambda: (EndActionHandler(), GotoActionHandler(), RetryActionHandler()))

    async def decide(
        self,
        *,
        request: "StepExecutionRequest",
        actions: Sequence[Action],
        failed: bool,
        current_result: "StepResult | None",
    ) -> ActionDecision:
        evaluator = request.evaluator(current_result=current_result)
        for action in actions:
            if action.criteria:
                try:
                    request.services.criteria_engine.assert_criteria(action.criteria, evaluator)
                except Exception:
                    continue
            for handler in self.handlers:
                if handler.supports(action):
                    decision = await handler.handle(ActionRequest(request, action, failed=failed, attempt=request.attempt_state.attempt))
                    await request.services.event_bus.emit(
                        ExecutionEvent.create(
                            run_id=request.run_state.run_id,
                            type=CoreEventType.ACTION_SELECTED,
                            severity=EventSeverity.INFO,
                            workflow_id=request.workflow.workflow_id,
                            step_id=request.step.step_id,
                            attempt=request.attempt_state.attempt,
                            payload=ActionSelectedPayload(
                                action_type=action.type,
                                action_name=action.name,
                                decision_type=decision.type,
                                target_step_id=decision.target_step_id,
                                target_workflow_id=decision.target_workflow_id,
                            ),
                        )
                    )
                    await _emit_decision_event(request, action, decision)
                    return decision
            raise ArazzoExecutionError(f"Unsupported action type: {action.type}")
        return ActionDecision.continue_()


async def _emit_decision_event(request: "StepExecutionRequest", action: Action, decision: ActionDecision) -> None:
    if decision.type == ActionDecisionType.GOTO_STEP:
        payload = ActionGotoPayload(action_name=action.name, target_step_id=decision.target_step_id, target_workflow_id=decision.target_workflow_id)
        event_type = CoreEventType.ACTION_GOTO
    elif decision.type == ActionDecisionType.RETRY_STEP:
        payload = ActionRetryPayload(action_name=action.name, retry_after_seconds=decision.retry_after_seconds, attempt=request.attempt_state.attempt)
        event_type = CoreEventType.ACTION_RETRY
    elif decision.type in {ActionDecisionType.END, ActionDecisionType.FAIL_WORKFLOW}:
        payload = ActionEndPayload(action_name=action.name, failed=decision.type == ActionDecisionType.FAIL_WORKFLOW)
        event_type = CoreEventType.ACTION_END
    else:
        return
    await request.services.event_bus.emit(
        ExecutionEvent.create(
            run_id=request.run_state.run_id,
            type=event_type,
            severity=EventSeverity.INFO,
            workflow_id=request.workflow.workflow_id,
            step_id=request.step.step_id,
            attempt=request.attempt_state.attempt,
            payload=payload,
        )
    )
    if decision.type == ActionDecisionType.RETRY_STEP and decision.retry_after_seconds:
        await asyncio.sleep(decision.retry_after_seconds)


from typing import TYPE_CHECKING
if TYPE_CHECKING:  # pragma: no cover
    from .request import StepExecutionRequest
    from .result import StepResult
