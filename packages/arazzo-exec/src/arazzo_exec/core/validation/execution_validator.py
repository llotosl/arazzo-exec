from __future__ import annotations

from collections.abc import Sequence

from arazzo_exec.core.ast import ArazzoDocument, Step
from arazzo_exec.core.executors import (
    OutputMapperRegistration,
    StepAssertionRegistration,
    StepDecoratorRegistration,
    StepExecutorRegistration,
    StepExecutorResolver,
    StepExecutorResolveContext,
)
from arazzo_exec.core.extensions import ExtensionRegistry
from arazzo_exec.core.expressions import referenced_step_outputs
from arazzo_exec.core.operations import OperationReferenceKind, OperationReferenceParser, ResolvedOperation, effective_source_type

from .diagnostic import Diagnostic, DiagnosticSeverity
from .validator import DocumentValidator


class ExecutionProfileValidator(DocumentValidator):
    def __init__(self, registry: ExtensionRegistry) -> None:
        self._registry = registry
        self._resolver = StepExecutorResolver(tuple(registry.step_executor_registrations))
        self._operation_reference_parser = OperationReferenceParser()

    def validate(self, target: object) -> Sequence[Diagnostic]:
        if not isinstance(target, ArazzoDocument):
            return []
        diagnostics: list[Diagnostic] = []
        seen: set[tuple[str, str, str]] = set()
        source_names = {source.name for source in target.source_descriptions}
        workflow_ids = {workflow.workflow_id for workflow in target.workflows}
        for workflow_index, workflow in enumerate(target.workflows):
            step_ids = {step.step_id for step in workflow.steps}
            dependencies_by_step: dict[str, set[str]] = {}
            for step_index, step in enumerate(workflow.steps):
                pointer = f"/workflows/{workflow_index}/steps/{step_index}"
                resolved_operation: ResolvedOperation | None = None
                try:
                    reference = self._operation_reference_parser.parse(target, workflow, step)
                    if reference is not None:
                        if reference.source_name is None:
                            diagnostics.append(
                                Diagnostic(
                                    code="AE030",
                                    severity=DiagnosticSeverity.ERROR,
                                    message=f"Operation reference requires sourceDescription or x-ae-source: {reference.raw_value}",
                                    pointer=_reference_pointer(step, pointer),
                                )
                            )
                        elif reference.source_name not in source_names:
                            diagnostics.append(
                                Diagnostic(
                                    code="AE031",
                                    severity=DiagnosticSeverity.ERROR,
                                    message=f"Unknown sourceDescription: {reference.source_name!r}",
                                    pointer=_reference_pointer(step, pointer),
                                )
                            )
                        else:
                            source = target.source_by_name(reference.source_name)
                            resolver_matches = _operation_resolver_matches(self._registry, target, workflow, step, source, reference)
                            override = step.operation_resolver_override
                            if override is not None:
                                resolver_matches = tuple(name for name in resolver_matches if name == override)
                            if not resolver_matches:
                                diagnostics.append(
                                    Diagnostic(
                                        code="AE103",
                                        severity=DiagnosticSeverity.ERROR,
                                        message=f"No operation resolver for source {source.name!r} ({effective_source_type(source)})",
                                        pointer=_reference_pointer(step, pointer),
                                    )
                                )
                            elif len(resolver_matches) > 1:
                                diagnostics.append(
                                    Diagnostic(
                                        code="AE104",
                                        severity=DiagnosticSeverity.ERROR,
                                        message="Ambiguous operation resolver: " + ", ".join(resolver_matches),
                                        pointer=_reference_pointer(step, pointer),
                                    )
                                )
                            resolved_operation = _placeholder_resolved_operation(source, reference)
                except Exception as exc:  # noqa: BLE001 - map reference parse failures into diagnostics.
                    diagnostics.append(Diagnostic(code="AE100", severity=DiagnosticSeverity.ERROR, message=str(exc), pointer=pointer))
                try:
                    binding = self._resolver.resolve(step, target, workflow=workflow, resolved_operation=resolved_operation)
                except Exception as exc:  # noqa: BLE001 - convert validation failures into diagnostics.
                    diagnostics.append(Diagnostic(code="AE010", severity=DiagnosticSeverity.ERROR, message=str(exc), pointer=pointer))
                else:
                    diagnostics.extend(_validate_registration(binding.registration, step, target, pointer=pointer, seen=seen))
                    if binding.registration.validator is not None and binding.spec is not None:
                        diagnostics.extend(_with_pointer(binding.registration.validator.validate(binding.spec), pointer=pointer, seen=seen))
                context = StepExecutorResolveContext(document=target, workflow=workflow, step=step, resolved_operation=resolved_operation)
                for registration in self._registry.step_decorator_registrations:
                    if registration.selector.matches_context(context):
                        diagnostics.extend(_validate_registration(registration, step, target, pointer=pointer, seen=seen))
                for registration in self._registry.step_assertion_registrations:
                    if registration.selector.matches_context(context):
                        diagnostics.extend(_validate_registration(registration, step, target, pointer=pointer, seen=seen))
                for registration in self._registry.output_mapper_registrations:
                    if registration.selector.matches_context(context):
                        diagnostics.extend(_validate_registration(registration, step, target, pointer=pointer, seen=seen))
                if step.workflow_id is not None and step.workflow_id not in workflow_ids:
                    diagnostics.append(Diagnostic(code="AE032", severity=DiagnosticSeverity.ERROR, message=f"Unknown workflowId: {step.workflow_id!r}", pointer=f"{pointer}/workflowId"))
                dependencies = set(step.depends_on)
                dependencies.update(ref for ref in referenced_step_outputs(step.raw) if ref != step.step_id)
                dependencies_by_step[step.step_id] = dependencies
                for dependency in sorted(dependencies):
                    if dependency not in step_ids:
                        diagnostics.append(Diagnostic(code="AE020", severity=DiagnosticSeverity.ERROR, message=f"Unknown dependency {dependency!r} for step {step.step_id!r}", pointer=f"{pointer}/dependsOn"))
            diagnostics.extend(_dependency_cycle_diagnostics(workflow_index, dependencies_by_step))
        return diagnostics


def _operation_resolver_matches(registry: ExtensionRegistry, document, workflow, step, source, reference) -> tuple[str, ...]:
    from arazzo_exec.core.operations import OperationResolveRequest
    from arazzo_exec.core.execution import RuntimeServices, RunState

    request = OperationResolveRequest(
        document=document,
        workflow=workflow,
        step=step,
        reference=reference,
        source=source,
        source_index=RunState(run_id="validation", workflow_id=workflow.workflow_id, inputs={}, runtime={}).source_index,
        services=RuntimeServices.default_local(),
    )
    return registry.operation_resolvers.matching_names(request)


def _placeholder_resolved_operation(source, reference) -> ResolvedOperation:
    source_type = effective_source_type(source)
    kind = f"{source_type}.operation"
    if source_type == "openapi":
        kind = "openapi.http"
    elif source_type == "asyncapi":
        kind = "asyncapi.channel" if reference.kind == OperationReferenceKind.CHANNEL_PATH else "asyncapi.operation"
    return ResolvedOperation(
        resolver_name="validation.placeholder",
        source_name=source.name,
        source_type=source_type,
        source_url=source.url,
        reference=reference,
        kind=kind,
        operation_key=reference.value,
        raw_operation={},
        raw_source_document={},
        metadata=None,
        extensions={},
    )


def _reference_pointer(step: Step, pointer: str) -> str:
    if step.operation_id is not None:
        return f"{pointer}/operationId"
    if step.operation_path is not None:
        return f"{pointer}/operationPath"
    if step.channel_path is not None:
        return f"{pointer}/channelPath"
    return pointer


def _validate_registration(
    registration: StepExecutorRegistration | StepDecoratorRegistration | StepAssertionRegistration | OutputMapperRegistration,
    step: Step,
    document: ArazzoDocument,
    *,
    pointer: str,
    seen: set[tuple[str, str, str]],
) -> list[Diagnostic]:
    diagnostics: list[Diagnostic] = []
    validator = registration.validator
    if validator is None:
        return diagnostics
    diagnostics.extend(_with_pointer(validator.validate(step), pointer=pointer, seen=seen))
    if registration.spec_loader is not None:
        try:
            spec = registration.spec_loader.load(step)
        except Exception as exc:  # noqa: BLE001 - map spec load failures into diagnostics.
            diagnostics.append(Diagnostic(code="AE013", severity=DiagnosticSeverity.ERROR, message=f"{registration.name} spec error: {exc}", pointer=pointer))
        else:
            if spec is not None:
                diagnostics.extend(_with_pointer(validator.validate(spec), pointer=pointer, seen=seen))
    return diagnostics


def _with_pointer(diagnostics: Sequence[Diagnostic], *, pointer: str, seen: set[tuple[str, str, str]]) -> list[Diagnostic]:
    result: list[Diagnostic] = []
    for diagnostic in diagnostics:
        fixed_pointer = diagnostic.pointer or pointer
        key = (diagnostic.code, fixed_pointer, diagnostic.message)
        if key in seen:
            continue
        seen.add(key)
        if diagnostic.pointer:
            result.append(diagnostic)
        else:
            result.append(
                Diagnostic(
                    code=diagnostic.code,
                    severity=diagnostic.severity,
                    message=diagnostic.message,
                    pointer=fixed_pointer,
                    location=diagnostic.location,
                    hint=diagnostic.hint,
                )
            )
    return result


def _dependency_cycle_diagnostics(workflow_index: int, dependencies_by_step: dict[str, set[str]]) -> list[Diagnostic]:
    diagnostics: list[Diagnostic] = []
    visiting: set[str] = set()
    visited: set[str] = set()
    stack: list[str] = []
    reported: set[tuple[str, ...]] = set()

    def visit(step_id: str) -> None:
        if step_id in visited:
            return
        if step_id in visiting:
            try:
                start = stack.index(step_id)
            except ValueError:
                cycle = (step_id, step_id)
            else:
                cycle = tuple(stack[start:] + [step_id])
            if cycle not in reported:
                reported.add(cycle)
                diagnostics.append(
                    Diagnostic(
                        code="AE021",
                        severity=DiagnosticSeverity.ERROR,
                        message="Dependency cycle: " + " -> ".join(cycle),
                        pointer=f"/workflows/{workflow_index}/steps",
                    )
                )
            return
        visiting.add(step_id)
        stack.append(step_id)
        for dependency in sorted(dependencies_by_step.get(step_id, set())):
            if dependency in dependencies_by_step:
                visit(dependency)
        stack.pop()
        visiting.remove(step_id)
        visited.add(step_id)

    for step_id in sorted(dependencies_by_step):
        visit(step_id)
    return diagnostics
