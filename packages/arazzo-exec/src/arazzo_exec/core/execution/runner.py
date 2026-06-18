from __future__ import annotations

import asyncio
import traceback
from dataclasses import replace
from pathlib import Path
from time import perf_counter
from typing import Any
from uuid import uuid4

from arazzo_exec.core.ast import ArazzoDocument
from arazzo_exec.core.errors import ArazzoExecutionError
from arazzo_exec.core.events import (
    AssertionPayload,
    CoreEventType,
    ErrorInfo,
    EventBus,
    EventRecorder,
    EventSeverity,
    ExecutionEvent,
    ExecutorSelectedPayload,
    RedactionEventProcessor,
    RunCompletedPayload,
    RunStartedPayload,
    StepCompletedPayload,
    StepFailedPayload,
    StepScheduledPayload,
    StepStartedPayload,
    WorkflowCompletedPayload,
    WorkflowStartedPayload,
)
from arazzo_exec.core.executors import (
    OpenApiOperationSelector,
    StepExecutorKind,
    StepExecutorRegistration,
    WorkflowReferenceSelector,
)
from arazzo_exec.core.executors.openapi import OpenApiHttpStepExecutor
from arazzo_exec.core.operations import (
    AsyncApiOperationResolver,
    OpenApiOperationResolver,
    OperationResolverRegistration,
    SourceTypeOperationResolverSelector,
)
from arazzo_exec.core.executors.workflow import NestedWorkflowStepExecutor
from arazzo_exec.core.extensions import ExtensionRegistry
from arazzo_exec.core.io import parse_arazzo_dict, parse_arazzo_path
from arazzo_exec.core.security import SecurityPolicy

from .actions import ActionDecisionType, ActionEngine
from .planner import PlannedStep, PlanBuilder, WorkflowPlan
from .request import StepExecutionRequest
from .resources import ResourceContext
from .result import StepResult, StepStatus, WorkflowResult
from .scheduler import run_dag
from .services import RuntimeServices
from .state import RunState, StepAttemptState, WorkflowState


class AsyncArazzoRunner:
    def __init__(
        self,
        document: ArazzoDocument,
        *,
        registry: ExtensionRegistry | None = None,
        services: RuntimeServices | None = None,
        event_recorder: EventRecorder | None = None,
    ) -> None:
        self.document = document
        self.registry = registry or build_core_registry()
        self.event_recorder = event_recorder or EventRecorder()
        namespaces = dict(self.registry.expression_namespaces)
        if services is None:
            self.services = RuntimeServices.default_local(
                namespaces=namespaces,
                event_bus=EventBus(sinks=(self.event_recorder,), processors=(RedactionEventProcessor(),)),
            )
        else:
            configured_services = services.with_expression_namespaces(namespaces)
            self.services = replace(
                configured_services,
                event_bus=_event_bus_with_recorder(configured_services.event_bus, self.event_recorder),
            )
        self.action_engine = ActionEngine()

    @classmethod
    def from_path(
        cls,
        path: str | Path,
        *,
        registry: ExtensionRegistry | None = None,
        services: RuntimeServices | None = None,
        event_recorder: EventRecorder | None = None,
    ) -> "AsyncArazzoRunner":
        return cls(parse_arazzo_path(path), registry=registry, services=services, event_recorder=event_recorder)

    @classmethod
    def from_dict(
        cls,
        data: dict[str, Any],
        *,
        path: str | Path | None = None,
        registry: ExtensionRegistry | None = None,
        services: RuntimeServices | None = None,
        event_recorder: EventRecorder | None = None,
    ) -> "AsyncArazzoRunner":
        return cls(parse_arazzo_dict(data, path=path), registry=registry, services=services, event_recorder=event_recorder)

    async def run(
        self,
        workflow_id: str | None = None,
        *,
        inputs: dict[str, Any] | None = None,
        runtime: dict[str, Any] | None = None,
        parallel: bool | None = None,
        raise_on_error: bool = False,
    ) -> WorkflowResult:
        workflow = self.document.workflow_by_id(workflow_id)
        merged_runtime = self._merge_runtime(runtime)
        if parallel is None:
            parallel = bool(merged_runtime.get("parallel", False))
        services = self._services_for_runtime(merged_runtime)
        run_state = RunState(
            run_id=str(uuid4()),
            workflow_id=workflow.workflow_id,
            inputs=inputs or {},
            runtime=merged_runtime,
        )
        workflow_state = WorkflowState(workflow_id=workflow.workflow_id)
        started = perf_counter()
        resource_context = ResourceContext(
            document=self.document,
            run_id=run_state.run_id,
            workflow_id=workflow.workflow_id,
            runtime=merged_runtime,
            resources=run_state.resources,
            event_bus=services.event_bus,
        )
        resource_lease = None
        result: WorkflowResult | None = None
        await self._emit(
            services,
            run_state,
            CoreEventType.RUN_STARTED,
            workflow_id=workflow.workflow_id,
            payload=RunStartedPayload(workflow_id=workflow.workflow_id, input_keys=tuple(sorted(run_state.inputs.keys())), parallel=parallel),
        )
        await self._emit(
            services,
            run_state,
            CoreEventType.WORKFLOW_STARTED,
            workflow_id=workflow.workflow_id,
            payload=WorkflowStartedPayload(workflow_id=workflow.workflow_id, step_count=len(workflow.steps)),
        )
        try:
            resource_lease = await services.resource_manager.start(resource_context)
            plan = await PlanBuilder(self.registry).build_workflow(self.document, workflow, run_state=run_state, services=services)
            for planned in plan.steps:
                await self._emit(
                    services,
                    run_state,
                    CoreEventType.STEP_SCHEDULED,
                    workflow_id=workflow.workflow_id,
                    step_id=planned.step.step_id,
                    payload=StepScheduledPayload(step_id=planned.step.step_id, dependency_ids=planned.dependency_ids),
                )
            if parallel:
                if _plan_has_actions(plan):
                    raise ArazzoExecutionError("parallel execution is not supported for workflows with onSuccess/onFailure actions")

                async def execute_and_store(planned: PlannedStep) -> StepResult:
                    result = await self._execute_planned_step(planned, run_state, workflow_state, services, attempt=1)
                    run_state.step_results[planned.step.step_id] = result
                    return result

                completed = await run_dag(plan, execute_and_store)
                run_state.step_results.update(completed)
                failed = [result for result in completed.values() if not result.success]
                if failed:
                    first = failed[0]
                    raise ArazzoExecutionError(first.error.message if first.error else f"Step failed: {first.step_id}")
            else:
                await self._run_sequential(plan, run_state, workflow_state, services)
            evaluator = services.expression_engine.create_evaluator(run_state)
            outputs = {name: evaluator.evaluate(expression) for name, expression in workflow.outputs.items()}
            run_state.workflow_outputs.update(outputs)
            await self._emit(
                services,
                run_state,
                CoreEventType.WORKFLOW_COMPLETED,
                workflow_id=workflow.workflow_id,
                payload=WorkflowCompletedPayload(workflow_id=workflow.workflow_id, success=True, output_keys=tuple(sorted(outputs.keys()))),
            )
            await self._emit(
                services,
                run_state,
                CoreEventType.RUN_COMPLETED,
                workflow_id=workflow.workflow_id,
                payload=RunCompletedPayload(workflow_id=workflow.workflow_id, success=True, output_keys=tuple(sorted(outputs.keys())), duration_ms=(perf_counter() - started) * 1000),
            )
            result = WorkflowResult(workflow_id=workflow.workflow_id, success=True, outputs=outputs, steps=dict(run_state.step_results))
        except Exception as exc:
            error = ErrorInfo(type=exc.__class__.__name__, message=str(exc), traceback=traceback.format_exc())
            await self._emit(services, run_state, CoreEventType.WORKFLOW_FAILED, severity=EventSeverity.ERROR, workflow_id=workflow.workflow_id, error=error)
            await self._emit(services, run_state, CoreEventType.RUN_FAILED, severity=EventSeverity.ERROR, workflow_id=workflow.workflow_id, error=error)
            if raise_on_error:
                raise
            result = WorkflowResult(workflow_id=workflow.workflow_id, success=False, outputs={}, steps=dict(run_state.step_results), error=error)
        finally:
            if resource_lease is not None:
                await services.resource_manager.stop(resource_lease)
        if result is None:
            raise ArazzoExecutionError("Workflow did not produce a result")
        return replace(result, events=tuple(self.event_recorder.events))

    def _merge_runtime(self, runtime: dict[str, Any] | None) -> dict[str, Any]:
        root_runtime = self.document.extensions.get("x-ae-runtime")
        merged_runtime: dict[str, Any] = {}
        if isinstance(root_runtime, dict):
            merged_runtime.update(root_runtime)
        merged_runtime.update(runtime or {})
        return merged_runtime

    def _services_for_runtime(self, runtime: dict[str, Any]) -> RuntimeServices:
        policy = SecurityPolicy.from_runtime(runtime, base=self.services.security_policy)
        services = self.services.with_security_policy(policy)
        return services.with_resources(self.registry.runtime_resources)

    async def _run_sequential(self, plan: WorkflowPlan, run_state: RunState, workflow_state: WorkflowState, services: RuntimeServices) -> None:
        index_by_step_id = {planned.step.step_id: index for index, planned in enumerate(plan.steps)}
        attempts: dict[str, int] = {}
        pc = 0
        while pc < len(plan.steps):
            planned = plan.steps[pc]
            step_id = planned.step.step_id
            for dependency in planned.dependency_ids:
                if dependency not in run_state.step_results:
                    raise ArazzoExecutionError(f"Step {step_id} depends on unfinished step {dependency}")
                if not run_state.step_results[dependency].success:
                    raise ArazzoExecutionError(f"Step {step_id} depends on failed step {dependency}")
            attempts[step_id] = attempts.get(step_id, 0) + 1
            result = await self._execute_planned_step(planned, run_state, workflow_state, services, attempt=attempts[step_id])
            run_state.step_results[step_id] = result
            if result.success:
                decision = await self._decide(planned, run_state, workflow_state, services, result, failed=False, attempt=attempts[step_id])
                if decision.type == ActionDecisionType.END:
                    break
                if decision.type == ActionDecisionType.GOTO_STEP:
                    pc = _target_index(index_by_step_id, decision.target_step_id)
                    continue
                if decision.type == ActionDecisionType.CALL_WORKFLOW:
                    await self._run_action_workflow(decision.target_workflow_id, run_state)
                pc += 1
                continue
            decision = await self._decide(planned, run_state, workflow_state, services, result, failed=True, attempt=attempts[step_id])
            if decision.type == ActionDecisionType.RETRY_STEP:
                continue
            if decision.type == ActionDecisionType.GOTO_STEP:
                pc = _target_index(index_by_step_id, decision.target_step_id)
                continue
            if decision.type == ActionDecisionType.CALL_WORKFLOW:
                await self._run_action_workflow(decision.target_workflow_id, run_state)
                pc += 1
                continue
            message = result.error.message if result.error else f"Step failed: {step_id}"
            raise ArazzoExecutionError(message)

    async def _decide(self, planned: PlannedStep, run_state: RunState, workflow_state: WorkflowState, services: RuntimeServices, result: StepResult, *, failed: bool, attempt: int):
        step = planned.step
        request = self._make_request(planned, run_state, workflow_state, services, attempt=attempt)
        return await self.action_engine.decide(
            request=request,
            actions=step.on_failure if failed else step.on_success,
            failed=failed,
            current_result=result,
        )

    async def _run_action_workflow(self, workflow_id: str | None, run_state: RunState) -> None:
        if not workflow_id:
            raise ArazzoExecutionError("Action workflow call requires workflowId")
        result = await self.run(workflow_id, inputs=dict(run_state.inputs), runtime=dict(run_state.runtime), parallel=False, raise_on_error=False)
        if not result.success:
            raise ArazzoExecutionError(result.error.message if result.error else f"Action workflow failed: {workflow_id}")

    def _make_request(self, planned: PlannedStep, run_state: RunState, workflow_state: WorkflowState, services: RuntimeServices, *, attempt: int) -> StepExecutionRequest:
        return StepExecutionRequest(
            document=self.document,
            workflow=self.document.workflow_by_id(workflow_state.workflow_id),
            step=planned.step,
            planned_step=planned,
            run_state=run_state,
            workflow_state=workflow_state,
            attempt_state=StepAttemptState(step_id=planned.step.step_id, attempt=attempt),
            services=services,
            registry=self.registry,
        )

    async def _execute_planned_step(self, planned: PlannedStep, run_state: RunState, workflow_state: WorkflowState, services: RuntimeServices, *, attempt: int) -> StepResult:
        step = planned.step
        request = self._make_request(planned, run_state, workflow_state, services, attempt=attempt)
        await self._emit(
            services,
            run_state,
            CoreEventType.EXECUTOR_SELECTED,
            workflow_id=workflow_state.workflow_id,
            step_id=step.step_id,
            attempt=attempt,
            payload=ExecutorSelectedPayload(step_id=step.step_id, executor_name=planned.executor_binding.registration.name, selector=planned.executor_binding.registration.selector.describe()),
        )
        await self._emit(
            services,
            run_state,
            CoreEventType.STEP_STARTED,
            workflow_id=workflow_state.workflow_id,
            step_id=step.step_id,
            attempt=attempt,
            payload=StepStartedPayload(step_id=step.step_id, executor_name=planned.executor_binding.registration.name, attempt=attempt),
        )
        started = perf_counter()
        try:
            async def call_base(inner_request: StepExecutionRequest) -> StepResult:
                return await planned.executor_binding.registration.executor.execute(inner_request, planned.executor_binding.spec)

            executor_callable = call_base
            for decorator_binding in reversed(planned.decorators):
                previous = executor_callable

                async def wrapped(inner_request: StepExecutionRequest, binding=decorator_binding, next_executor=previous) -> StepResult:
                    return await binding.registration.decorator.execute(inner_request, binding.spec, next_executor)

                executor_callable = wrapped

            result = await executor_callable(request)
            if not result.success:
                return await self._finalize_failed_result(result, run_state, workflow_state, services, step.step_id, attempt, started)
            evaluator = request.evaluator(current_result=result)
            if step.success_criteria:
                services.criteria_engine.assert_criteria(step.success_criteria, evaluator)
            outputs = dict(result.outputs)
            if step.outputs:
                outputs.update({name: evaluator.evaluate(expression) for name, expression in step.outputs.items()})
            for output_mapping in planned.output_mappers:
                mapped = await output_mapping.registration.mapper.map_outputs(request, output_mapping.spec, result)
                outputs.update(mapped)
            if outputs != dict(result.outputs):
                result = replace(result, outputs=outputs)
            for assertion in planned.assertions:
                await self._emit(
                    services,
                    run_state,
                    CoreEventType.ASSERTION_STARTED,
                    workflow_id=workflow_state.workflow_id,
                    step_id=step.step_id,
                    attempt=attempt,
                    payload=AssertionPayload(name=assertion.registration.name, success=False),
                )
                assertion_result = await assertion.registration.assertion.assert_after(request, assertion.spec, result)
                await self._emit(
                    services,
                    run_state,
                    CoreEventType.ASSERTION_PASSED if assertion_result.success else CoreEventType.ASSERTION_FAILED,
                    severity=EventSeverity.INFO if assertion_result.success else EventSeverity.ERROR,
                    workflow_id=workflow_state.workflow_id,
                    step_id=step.step_id,
                    attempt=attempt,
                    payload=AssertionPayload(name=assertion_result.name, success=assertion_result.success, message=assertion_result.message),
                )
                if not assertion_result.success:
                    raise ArazzoExecutionError(assertion_result.message or f"Assertion failed: {assertion_result.name}")
            result = replace(result, duration_ms=(perf_counter() - started) * 1000)
            workflow_state.completed_step_ids.add(step.step_id)
            await self._emit(
                services,
                run_state,
                CoreEventType.STEP_COMPLETED,
                workflow_id=workflow_state.workflow_id,
                step_id=step.step_id,
                attempt=attempt,
                payload=StepCompletedPayload(step_id=step.step_id, success=result.success, output_keys=tuple(sorted(result.outputs.keys())), duration_ms=result.duration_ms),
            )
            return result
        except Exception as exc:
            error = ErrorInfo(type=exc.__class__.__name__, message=str(exc), traceback=traceback.format_exc())
            result = StepResult(step_id=step.step_id, status=StepStatus.FAILED, success=False, error=error, duration_ms=(perf_counter() - started) * 1000)
            await self._emit(
                services,
                run_state,
                CoreEventType.STEP_FAILED,
                severity=EventSeverity.ERROR,
                workflow_id=workflow_state.workflow_id,
                step_id=step.step_id,
                attempt=attempt,
                payload=StepFailedPayload(step_id=step.step_id, error_type=error.type, error_message=error.message, attempt=attempt),
                error=error,
            )
            return result

    async def _finalize_failed_result(self, result: StepResult, run_state: RunState, workflow_state: WorkflowState, services: RuntimeServices, step_id: str, attempt: int, started: float) -> StepResult:
        error = result.error or ErrorInfo(type="ExecutionError", message=f"Step failed: {step_id}")
        result = replace(result, error=error, duration_ms=(perf_counter() - started) * 1000)
        await self._emit(
            services,
            run_state,
            CoreEventType.STEP_FAILED,
            severity=EventSeverity.ERROR,
            workflow_id=workflow_state.workflow_id,
            step_id=step_id,
            attempt=attempt,
            payload=StepFailedPayload(step_id=step_id, error_type=error.type, error_message=error.message, attempt=attempt),
            error=error,
        )
        return result

    async def _emit(
        self,
        services: RuntimeServices,
        run_state: RunState,
        type: str,
        *,
        severity: EventSeverity = EventSeverity.INFO,
        workflow_id: str | None = None,
        step_id: str | None = None,
        attempt: int | None = None,
        payload: object | None = None,
        error: ErrorInfo | None = None,
    ) -> None:
        await services.event_bus.emit(
            ExecutionEvent.create(
                run_id=run_state.run_id,
                type=type,
                severity=severity,
                workflow_id=workflow_id,
                step_id=step_id,
                attempt=attempt,
                payload=payload,
                error=error,
            )
        )


def _event_bus_with_recorder(event_bus: EventBus, recorder: EventRecorder) -> EventBus:
    if any(sink is recorder for sink in event_bus.sinks):
        return event_bus
    return EventBus(sinks=(*event_bus.sinks, recorder), processors=event_bus.processors)


class ArazzoRunner:
    def __init__(self, document: ArazzoDocument, *, registry: ExtensionRegistry | None = None, services: RuntimeServices | None = None, event_recorder: EventRecorder | None = None) -> None:
        self._async_runner = AsyncArazzoRunner(document, registry=registry, services=services, event_recorder=event_recorder)

    @classmethod
    def from_path(cls, path: str | Path, *, registry: ExtensionRegistry | None = None, services: RuntimeServices | None = None, event_recorder: EventRecorder | None = None) -> "ArazzoRunner":
        return cls(parse_arazzo_path(path), registry=registry, services=services, event_recorder=event_recorder)

    @classmethod
    def from_dict(cls, data: dict[str, Any], *, path: str | Path | None = None, registry: ExtensionRegistry | None = None, services: RuntimeServices | None = None, event_recorder: EventRecorder | None = None) -> "ArazzoRunner":
        return cls(parse_arazzo_dict(data, path=path), registry=registry, services=services, event_recorder=event_recorder)

    def run(self, workflow_id: str | None = None, *, inputs: dict[str, Any] | None = None, runtime: dict[str, Any] | None = None, parallel: bool | None = None, raise_on_error: bool = False) -> WorkflowResult:
        return asyncio.run(self._async_runner.run(workflow_id, inputs=inputs, runtime=runtime, parallel=parallel, raise_on_error=raise_on_error))


def build_core_registry() -> ExtensionRegistry:
    registry = ExtensionRegistry()
    registry.register_operation_resolver(
        OperationResolverRegistration(
            name="core.openapi.operation",
            selector=SourceTypeOperationResolverSelector("openapi"),
            resolver=OpenApiOperationResolver(),
            description="Resolve OpenAPI operationId and operationPath references.",
        )
    )
    registry.register_operation_resolver(
        OperationResolverRegistration(
            name="core.asyncapi.operation",
            selector=SourceTypeOperationResolverSelector("asyncapi"),
            resolver=AsyncApiOperationResolver(),
            description="Resolve AsyncAPI operationId, operationPath and channelPath references.",
        )
    )
    registry.register_step_executor(
        StepExecutorRegistration(
            name="core.openapi.http",
            kind=StepExecutorKind.STANDARD_OPERATION,
            selector=OpenApiOperationSelector(),
            executor=OpenApiHttpStepExecutor(),
        )
    )
    registry.register_step_executor(
        StepExecutorRegistration(
            name="core.workflow.nested",
            kind=StepExecutorKind.NESTED_WORKFLOW,
            selector=WorkflowReferenceSelector(),
            executor=NestedWorkflowStepExecutor(),
        )
    )
    registry.register_known_extension_keys(("x-ae-runtime", "x-ae-parameters", "x-ae-executor", "x-ae-operationResolver", "x-ae-source", "x-ae-inputs"))
    return registry

def _target_index(index_by_step_id: dict[str, int], step_id: str | None) -> int:
    if step_id is None:
        raise ArazzoExecutionError("Action decision does not contain target stepId")
    if step_id not in index_by_step_id:
        raise ArazzoExecutionError(f"Action target step does not exist: {step_id}")
    return index_by_step_id[step_id]


def _plan_has_actions(plan: WorkflowPlan) -> bool:
    return any(planned.step.on_success or planned.step.on_failure for planned in plan.steps)
