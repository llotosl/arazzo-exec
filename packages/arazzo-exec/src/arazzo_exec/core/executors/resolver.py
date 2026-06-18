from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from arazzo_exec.core.ast import ArazzoDocument, Step, Workflow
from arazzo_exec.core.errors import AmbiguousStepExecutorError, StepExecutorNotFoundError
from arazzo_exec.core.operations import ResolvedOperation

from .registry import StepExecutorBinding, StepExecutorRegistration
from .selector import StepExecutorResolveContext


@dataclass(frozen=True, slots=True)
class StepExecutorResolver:
    registrations: tuple[StepExecutorRegistration, ...]

    def resolve(
        self,
        context: StepExecutorResolveContext | Step,
        document: ArazzoDocument | None = None,
        *,
        workflow: Workflow | None = None,
        resolved_operation: ResolvedOperation | None = None,
    ) -> StepExecutorBinding:
        normalized = _normalize_context(context, document, workflow=workflow, resolved_operation=resolved_operation)
        matches = [registration for registration in self.registrations if registration.selector.matches_context(normalized)]
        override = normalized.step.executor_override
        if override is not None:
            matches = [registration for registration in matches if registration.name == override]
        if not matches:
            raise StepExecutorNotFoundError(normalized.step.step_id)
        if len(matches) > 1:
            raise AmbiguousStepExecutorError(normalized.step.step_id, [registration.name for registration in matches])
        registration = matches[0]
        spec = registration.spec_loader.load(normalized.step) if registration.spec_loader is not None else None
        return StepExecutorBinding(registration=registration, spec=spec)

    def matching_names(
        self,
        context: StepExecutorResolveContext | Step,
        document: ArazzoDocument | None = None,
        *,
        workflow: Workflow | None = None,
        resolved_operation: ResolvedOperation | None = None,
    ) -> tuple[str, ...]:
        normalized = _normalize_context(context, document, workflow=workflow, resolved_operation=resolved_operation)
        return tuple(registration.name for registration in self.registrations if registration.selector.matches_context(normalized))


def _normalize_context(
    context: StepExecutorResolveContext | Step,
    document: ArazzoDocument | None,
    *,
    workflow: Workflow | None,
    resolved_operation: ResolvedOperation | None,
) -> StepExecutorResolveContext:
    if isinstance(context, StepExecutorResolveContext):
        return context
    if document is None:
        raise TypeError("document is required when resolving from a Step")
    return StepExecutorResolveContext(document=document, workflow=workflow, step=context, resolved_operation=resolved_operation)
