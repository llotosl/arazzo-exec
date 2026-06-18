from __future__ import annotations

import asyncio
import importlib
from dataclasses import dataclass
from typing import Any

from arazzo_exec.core.errors import ArazzoExecutionError
from arazzo_exec.core.events import EventSeverity, ExecutionEvent
from arazzo_exec.core.execution import StepExecutionRequest, StepResult
from arazzo_exec.core.extensions import StepExecutor

from .events import TemporalCompletedPayload, TemporalEventType, TemporalStartedPayload
from .spec import TemporalStepSpec


@dataclass(frozen=True, slots=True)
class TemporalResultData:
    result: Any


class TemporalStepExecutor(StepExecutor):
    async def execute(self, request: StepExecutionRequest, spec: object | None) -> StepResult:
        if not isinstance(spec, TemporalStepSpec):
            raise ArazzoExecutionError("x-ae-temporal spec did not load as TemporalStepSpec")
        evaluator = request.evaluator()
        action = spec.action or ("runWorkflow" if spec.workflow else "runActivity" if spec.activity else None)
        if action is None:
            raise ArazzoExecutionError("x-ae-temporal requires action or workflow/activity")
        target = spec.workflow or spec.activity
        if target is None:
            raise ArazzoExecutionError("x-ae-temporal requires workflow or activity")
        task_queue = str(evaluator.evaluate(spec.task_queue or "arazzo-temporal-test"))
        workflow_id = str(evaluator.evaluate(spec.workflow_id or "arazzo-workflow"))
        await request.services.event_bus.emit(
            ExecutionEvent.create(
                run_id=request.run_state.run_id,
                type=TemporalEventType.TEMPORAL_WORKFLOW_STARTED if action == "runWorkflow" else TemporalEventType.TEMPORAL_ACTIVITY_STARTED,
                severity=EventSeverity.INFO,
                workflow_id=request.workflow.workflow_id,
                step_id=request.step.step_id,
                attempt=request.attempt_state.attempt,
                payload=TemporalStartedPayload(action=action, target=target, workflow_id=workflow_id, task_queue=task_queue),
            )
        )
        result = await _run_temporal(spec, request, action=action, target=target, task_queue=task_queue, workflow_id=workflow_id)
        result = _plain_result(result)
        await request.services.event_bus.emit(
            ExecutionEvent.create(
                run_id=request.run_state.run_id,
                type=TemporalEventType.TEMPORAL_WORKFLOW_COMPLETED if action == "runWorkflow" else TemporalEventType.TEMPORAL_ACTIVITY_COMPLETED,
                severity=EventSeverity.INFO,
                workflow_id=request.workflow.workflow_id,
                step_id=request.step.step_id,
                attempt=request.attempt_state.attempt,
                payload=TemporalCompletedPayload(action=action, target=target),
            )
        )
        return StepResult.succeeded(
            request.step.step_id,
            outputs={"result": result},
            data=TemporalResultData(result=result),
            namespaces={"temporal": {"result": result}},
        )


async def _run_temporal(spec: TemporalStepSpec, request: StepExecutionRequest, *, action: str, target: str, task_queue: str, workflow_id: str) -> Any:
    try:
        from temporalio.testing import ActivityEnvironment, WorkflowEnvironment  # type: ignore
        from temporalio.worker import Worker  # type: ignore
    except Exception as exc:  # pragma: no cover
        raise ArazzoExecutionError("Temporal steps require temporalio. Install arazzo-exec[temporal] or [all].") from exc
    evaluator = request.evaluator()
    timeout_seconds = float(spec.timeout_ms) / 1000.0
    if action == "runActivity":
        activity = _import_ref(target)
        env = ActivityEnvironment()
        args = _temporal_args(spec, evaluator)
        return await asyncio.wait_for(env.run(activity, *args), timeout=timeout_seconds)
    if action == "runWorkflow":
        workflow = _import_ref(target)
        activities = [_import_ref(str(ref)) for ref in getattr(spec, "activities", ()) or ()]
        args = _temporal_args(spec, evaluator)
        async with await WorkflowEnvironment.start_time_skipping() as env:
            async with Worker(env.client, task_queue=task_queue, workflows=[workflow], activities=activities):
                return await asyncio.wait_for(env.client.execute_workflow(workflow.run, *args, id=workflow_id, task_queue=task_queue), timeout=timeout_seconds)
    raise ArazzoExecutionError(f"Unsupported x-ae-temporal action: {action}")


def _temporal_args(spec: TemporalStepSpec, evaluator) -> list[Any]:
    if spec.args:
        args = evaluator.evaluate(list(spec.args))
        if not isinstance(args, list):
            raise ArazzoExecutionError("x-ae-temporal.args must resolve to a list")
        return args
    return [evaluator.evaluate(dict(spec.input))]


def _import_ref(ref: str) -> Any:
    module_name, _, attr = ref.partition(":")
    if not module_name or not attr:
        raise ArazzoExecutionError(f"Expected import reference in module:attribute form, got {ref!r}")
    module = importlib.import_module(module_name)
    return getattr(module, attr)


def _plain_result(result: Any) -> Any:
    if hasattr(result, "model_dump"):
        return result.model_dump()
    if isinstance(result, (dict, list, str, int, float, bool, type(None))):
        return result
    if hasattr(result, "__dict__"):
        return dict(result.__dict__)
    return result
