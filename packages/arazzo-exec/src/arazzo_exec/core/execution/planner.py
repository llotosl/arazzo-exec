from __future__ import annotations

import traceback
from dataclasses import dataclass

from arazzo_exec.core.ast import ArazzoDocument, Step, Workflow
from arazzo_exec.core.errors import ArazzoExecutionError
from arazzo_exec.core.events import (
    CoreEventType,
    ErrorInfo,
    EventSeverity,
    ExecutionEvent,
    OperationResolutionFailedPayload,
    OperationResolvedPayload,
    OperationResolutionStartedPayload,
)
from arazzo_exec.core.executors import (
    OutputMapperBinding,
    StepAssertionBinding,
    StepDecoratorBinding,
    StepExecutorBinding,
    StepExecutorResolveContext,
    StepExecutorResolver,
)
from arazzo_exec.core.extensions.registry import ExtensionRegistry
from arazzo_exec.core.io import SourceIndex
from arazzo_exec.core.expressions import referenced_step_outputs
from arazzo_exec.core.operations import OperationReferenceParser, OperationResolveRequest, ResolvedOperation, select_source

from .services import RuntimeServices
from .state import RunState


@dataclass(frozen=True, slots=True)
class PlannedStep:
    step: Step
    explicit_dependencies: tuple[str, ...]
    implicit_dependencies: tuple[str, ...]
    executor_binding: StepExecutorBinding
    resolved_operation: ResolvedOperation | None = None
    decorators: tuple[StepDecoratorBinding, ...] = ()
    assertions: tuple[StepAssertionBinding, ...] = ()
    output_mappers: tuple[OutputMapperBinding, ...] = ()

    @property
    def dependency_ids(self) -> tuple[str, ...]:
        seen: set[str] = set()
        result: list[str] = []
        for dep in (*self.explicit_dependencies, *self.implicit_dependencies):
            if dep not in seen:
                result.append(dep)
                seen.add(dep)
        return tuple(result)


@dataclass(frozen=True, slots=True)
class WorkflowPlan:
    workflow: Workflow
    steps: tuple[PlannedStep, ...]

    def step_by_id(self, step_id: str) -> PlannedStep:
        for step in self.steps:
            if step.step.step_id == step_id:
                return step
        raise KeyError(step_id)


@dataclass(frozen=True, slots=True)
class ExecutionPlan:
    document: ArazzoDocument
    workflow_plans: tuple[WorkflowPlan, ...]

    def workflow_by_id(self, workflow_id: str) -> WorkflowPlan:
        for workflow in self.workflow_plans:
            if workflow.workflow.workflow_id == workflow_id:
                return workflow
        raise KeyError(workflow_id)


class PlanBuilder:
    def __init__(self, registry: ExtensionRegistry) -> None:
        self._registry = registry
        self._executor_resolver = StepExecutorResolver(tuple(registry.step_executor_registrations))
        self._operation_reference_parser = OperationReferenceParser()

    async def build_workflow(
        self,
        document: ArazzoDocument,
        workflow: Workflow,
        *,
        services: RuntimeServices,
        run_state: RunState | None = None,
        source_index: SourceIndex | None = None,
    ) -> WorkflowPlan:
        if run_state is None:
            run_state = RunState(
                run_id="planning",
                workflow_id=workflow.workflow_id,
                inputs={},
                runtime={},
                source_index=source_index or SourceIndex(),
            )
        step_ids = {step.step_id for step in workflow.steps}
        planned_steps: list[PlannedStep] = []
        for step in workflow.steps:
            resolved_operation = await self._resolve_operation(document, workflow, step, run_state=run_state, services=services)
            executor_binding = self._executor_resolver.resolve(step, document, workflow=workflow, resolved_operation=resolved_operation)
            context = StepExecutorResolveContext(document=document, workflow=workflow, step=step, resolved_operation=resolved_operation)
            explicit = tuple(dep for dep in step.depends_on if dep in step_ids)
            implicit = tuple(sorted(ref for ref in referenced_step_outputs(step.raw) if ref in step_ids and ref != step.step_id))
            decorators = tuple(
                StepDecoratorBinding(registration=registration, spec=registration.spec_loader.load(step) if registration.spec_loader is not None else None)
                for registration in self._registry.step_decorator_registrations
                if registration.selector.matches_context(context)
            )
            assertions = tuple(
                StepAssertionBinding(registration=registration, spec=registration.spec_loader.load(step) if registration.spec_loader is not None else None)
                for registration in self._registry.step_assertion_registrations
                if registration.selector.matches_context(context)
            )
            output_mappers = tuple(
                OutputMapperBinding(registration=registration, spec=registration.spec_loader.load(step) if registration.spec_loader is not None else None)
                for registration in self._registry.output_mapper_registrations
                if registration.selector.matches_context(context)
            )
            planned_steps.append(
                PlannedStep(
                    step=step,
                    explicit_dependencies=explicit,
                    implicit_dependencies=implicit,
                    executor_binding=executor_binding,
                    resolved_operation=resolved_operation,
                    decorators=decorators,
                    assertions=assertions,
                    output_mappers=output_mappers,
                )
            )
        _validate_plan_dependencies(planned_steps, step_ids)
        return WorkflowPlan(workflow=workflow, steps=tuple(planned_steps))

    async def _resolve_operation(
        self,
        document: ArazzoDocument,
        workflow: Workflow,
        step: Step,
        *,
        run_state: RunState,
        services: RuntimeServices,
    ) -> ResolvedOperation | None:
        reference = self._operation_reference_parser.parse(document, workflow, step)
        if reference is None:
            return None
        source = select_source(document.source_descriptions, reference)
        await services.event_bus.emit(
            ExecutionEvent.create(
                run_id=run_state.run_id,
                type=CoreEventType.OPERATION_RESOLUTION_STARTED,
                severity=EventSeverity.INFO,
                workflow_id=workflow.workflow_id,
                step_id=step.step_id,
                payload=OperationResolutionStartedPayload(
                    step_id=step.step_id,
                    source_name=reference.source_name,
                    reference_kind=reference.kind.value,
                    reference_value=reference.raw_value,
                ),
            )
        )
        request = OperationResolveRequest(
            document=document,
            workflow=workflow,
            step=step,
            reference=reference,
            source=source,
            source_index=run_state.source_index,
            services=services,
        )
        try:
            resolved = await self._registry.operation_resolvers.resolve(request)
        except Exception as exc:
            await services.event_bus.emit(
                ExecutionEvent.create(
                    run_id=run_state.run_id,
                    type=CoreEventType.OPERATION_RESOLUTION_FAILED,
                    severity=EventSeverity.ERROR,
                    workflow_id=workflow.workflow_id,
                    step_id=step.step_id,
                    payload=OperationResolutionFailedPayload(
                        step_id=step.step_id,
                        source_name=reference.source_name,
                        error_type=exc.__class__.__name__,
                        error_message=str(exc),
                    ),
                    error=ErrorInfo(type=exc.__class__.__name__, message=str(exc), traceback=traceback.format_exc()),
                )
            )
            raise
        await services.event_bus.emit(
            ExecutionEvent.create(
                run_id=run_state.run_id,
                type=CoreEventType.OPERATION_RESOLVED,
                severity=EventSeverity.INFO,
                workflow_id=workflow.workflow_id,
                step_id=step.step_id,
                payload=OperationResolvedPayload(
                    step_id=step.step_id,
                    resolver_name=resolved.resolver_name,
                    source_name=resolved.source_name,
                    source_type=resolved.source_type,
                    operation_kind=resolved.kind,
                    operation_key=resolved.operation_key,
                ),
            )
        )
        return resolved


def _validate_plan_dependencies(planned_steps: list[PlannedStep], step_ids: set[str]) -> None:
    for planned in planned_steps:
        for dependency in planned.dependency_ids:
            if dependency not in step_ids:
                raise ArazzoExecutionError(f"Step {planned.step.step_id} depends on unknown step {dependency}")
