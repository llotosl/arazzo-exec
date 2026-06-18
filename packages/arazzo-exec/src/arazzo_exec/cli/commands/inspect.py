from __future__ import annotations

import asyncio
from pathlib import Path

from arazzo_exec.cli.registry import build_cli_registry

from uuid import uuid4

from arazzo_exec.core.execution import PlanBuilder, RunState, RuntimeServices
from arazzo_exec.core.io import parse_arazzo_path


def command_inspect(args) -> int:
    return asyncio.run(_command_inspect_async(args))


async def _command_inspect_async(args) -> int:
    document = parse_arazzo_path(Path(args.file))
    workflow = document.workflow_by_id(args.workflow)
    registry = build_cli_registry(args)
    services = RuntimeServices.default_local()
    run_state = RunState(run_id=str(uuid4()), workflow_id=workflow.workflow_id, inputs={}, runtime={})
    plan = await PlanBuilder(registry).build_workflow(document, workflow, run_state=run_state, services=services)
    print(f"workflow: {workflow.workflow_id}")
    for planned in plan.steps:
        print(f"step: {planned.step.step_id}")
        if planned.resolved_operation is not None:
            operation = planned.resolved_operation
            print(f"  operation resolver: {operation.resolver_name}")
            print(f"  operation kind: {operation.kind}")
            print(f"  operation source: {operation.source_name} ({operation.source_type})")
            if operation.operation_key:
                print(f"  operation key: {operation.operation_key}")
        else:
            print("  operation: -")
        print(f"  executor: {planned.executor_binding.registration.name}")
        print(f"  selector: {planned.executor_binding.registration.selector.describe()}")
        print(f"  dependencies: {', '.join(planned.dependency_ids) if planned.dependency_ids else '-'}")
        if planned.decorators:
            print("  decorators: " + ", ".join(item.registration.name for item in planned.decorators))
        if planned.assertions:
            print("  assertions: " + ", ".join(item.registration.name for item in planned.assertions))
    return 0
