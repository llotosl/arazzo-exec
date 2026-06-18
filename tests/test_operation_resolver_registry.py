from __future__ import annotations

import asyncio
from dataclasses import dataclass
from typing import Any

from arazzo_exec.core import ArazzoRunner, RuntimeServices, parse_arazzo_dict
from arazzo_exec.core.execution import PlanBuilder, RunState, StepResult
from arazzo_exec.core.executors import ResolvedOperationKindSelector, StepExecutorKind, StepExecutorRegistration
from arazzo_exec.core.extensions import StepExecutor
from arazzo_exec.core.extensions.registry import ExtensionRegistry
from arazzo_exec.core.io import SourceIndex
from arazzo_exec.core.operations import (
    OperationResolveRequest,
    OperationResolver,
    OperationResolverRegistration,
    ResolvedOperation,
    SourceTypeOperationResolverSelector,
)


@dataclass(frozen=True, slots=True)
class GraphQlMetadata:
    operation_name: str


class GraphQlResolver(OperationResolver):
    def __init__(self, resolver_name: str = "graphql.schema") -> None:
        self.resolver_name = resolver_name

    async def resolve(self, request: OperationResolveRequest) -> ResolvedOperation:
        return ResolvedOperation(
            resolver_name=self.resolver_name,
            source_name=request.source.name,
            source_type="graphql",
            source_url=request.source.url,
            reference=request.reference,
            kind="graphql.operation",
            operation_key=request.reference.value,
            raw_operation={"name": request.reference.value},
            raw_source_document={},
            metadata=GraphQlMetadata(operation_name=request.reference.value),
        )


class GraphQlExecutor(StepExecutor):
    async def execute(self, request, spec: object | None) -> StepResult:
        operation = request.resolved_operation
        assert operation is not None
        return StepResult.succeeded(request.step.step_id, outputs={"operation": operation.operation_key, "resolver": operation.resolver_name})


def workflow_data(*, resolver_override: str | None = None) -> dict[str, Any]:
    step: dict[str, Any] = {
        "stepId": "getUser",
        "operationId": "$sourceDescriptions.users.GetUser",
    }
    if resolver_override is not None:
        step["x-ae-operationResolver"] = {"name": resolver_override}
    return {
        "arazzo": "1.1.0",
        "info": {"title": "GraphQL", "version": "0.1.0"},
        "sourceDescriptions": [{"name": "users", "type": "graphql", "url": "./schema.graphql"}],
        "workflows": [
            {
                "workflowId": "graphqlFlow",
                "steps": [step],
                "outputs": {"operation": "$steps.getUser.outputs.operation", "resolver": "$steps.getUser.outputs.resolver"},
            }
        ],
    }


def graphql_registry(*resolver_names: str) -> ExtensionRegistry:
    registry = ExtensionRegistry()
    for name in resolver_names:
        registry.register_operation_resolver(
            OperationResolverRegistration(
                name=name,
                selector=SourceTypeOperationResolverSelector("graphql"),
                resolver=GraphQlResolver(name),
            )
        )
    registry.register_step_executor(
        StepExecutorRegistration(
            name="graphql.http",
            kind=StepExecutorKind.STANDARD_OPERATION,
            selector=ResolvedOperationKindSelector("graphql.operation"),
            executor=GraphQlExecutor(),
        )
    )
    registry.register_known_extension_keys(("x-ae-operationResolver", "x-ae-source"))
    return registry


def test_custom_operation_resolver_feeds_executor_selection() -> None:
    document = parse_arazzo_dict(workflow_data())
    services = RuntimeServices.default_local()
    runner = ArazzoRunner(document, registry=graphql_registry("graphql.schema"), services=services)

    result = runner.run("graphqlFlow")

    assert result.success
    assert result.outputs == {"operation": "GetUser", "resolver": "graphql.schema"}
    assert result.steps["getUser"].outputs == {"operation": "GetUser", "resolver": "graphql.schema"}


def test_operation_resolver_override_selects_explicit_resolver() -> None:
    document = parse_arazzo_dict(workflow_data(resolver_override="graphql.alt"))
    runner = ArazzoRunner(document, registry=graphql_registry("graphql.schema", "graphql.alt"))

    result = runner.run("graphqlFlow")

    assert result.success
    assert result.outputs["resolver"] == "graphql.alt"


def test_plan_contains_resolved_operation() -> None:
    document = parse_arazzo_dict(workflow_data())
    workflow = document.workflow_by_id("graphqlFlow")
    registry = graphql_registry("graphql.schema")

    plan = asyncio.run(
        PlanBuilder(registry).build_workflow(
            document,
            workflow,
            run_state=RunState(run_id="test", workflow_id="graphqlFlow", inputs={}, runtime={}),
            services=RuntimeServices.default_local(),
        )
    )

    planned = plan.step_by_id("getUser")
    assert planned.resolved_operation is not None
    assert planned.resolved_operation.kind == "graphql.operation"
    assert planned.executor_binding.registration.name == "graphql.http"
