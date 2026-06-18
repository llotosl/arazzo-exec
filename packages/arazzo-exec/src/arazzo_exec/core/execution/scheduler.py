from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable

from arazzo_exec.core.errors import ArazzoExecutionError

from .graph import dependency_graph
from .planner import PlannedStep, WorkflowPlan
from .result import StepResult


async def run_dag(plan: WorkflowPlan, execute_step: Callable[[PlannedStep], Awaitable[StepResult]]) -> dict[str, StepResult]:
    pending = {planned.step.step_id: planned for planned in plan.steps}
    completed: dict[str, StepResult] = {}
    deps = dependency_graph(plan)
    running: dict[str, asyncio.Task[StepResult]] = {}
    while pending or running:
        ready = [step_id for step_id, planned in pending.items() if deps[step_id].issubset(completed.keys())]
        for step_id in ready:
            planned = pending.pop(step_id)
            running[step_id] = asyncio.create_task(execute_step(planned))
        if not running:
            unresolved = {step_id: sorted(deps[step_id] - completed.keys()) for step_id in pending}
            raise ArazzoExecutionError(f"Workflow dependency cycle or unresolved dependencies: {unresolved}")
        done, _ = await asyncio.wait(running.values(), return_when=asyncio.FIRST_COMPLETED)
        for task in done:
            step_id = next(key for key, value in running.items() if value is task)
            del running[step_id]
            result = task.result()
            completed[step_id] = result
            if not result.success:
                for other in running.values():
                    other.cancel()
                return completed
    return completed
