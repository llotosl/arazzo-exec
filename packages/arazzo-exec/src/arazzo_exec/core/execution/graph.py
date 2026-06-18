from __future__ import annotations

from .planner import WorkflowPlan


def dependency_graph(plan: WorkflowPlan) -> dict[str, set[str]]:
    return {planned.step.step_id: set(planned.dependency_ids) for planned in plan.steps}
