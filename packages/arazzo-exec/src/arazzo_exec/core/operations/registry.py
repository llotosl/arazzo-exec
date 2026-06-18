from __future__ import annotations

from dataclasses import dataclass, field

from arazzo_exec.core.errors import ArazzoExecutionError

from .abc import OperationResolveRequest, OperationResolver
from .reference import operation_resolver_override
from .resolved import ResolvedOperation
from .selectors import OperationResolverSelector, make_select_request


class OperationResolverNotFoundError(ArazzoExecutionError):
    def __init__(self, step_id: str, source_name: str, source_type: str, reference: str) -> None:
        super().__init__(
            f"No operation resolver registered for step {step_id!r}, source {source_name!r} "
            f"of type {source_type!r}, reference {reference!r}"
        )
        self.step_id = step_id
        self.source_name = source_name
        self.source_type = source_type
        self.reference = reference


class AmbiguousOperationResolverError(ArazzoExecutionError):
    def __init__(self, step_id: str, source_name: str, candidates: tuple[str, ...]) -> None:
        super().__init__(f"Ambiguous operation resolver for step {step_id!r}, source {source_name!r}: {', '.join(candidates)}")
        self.step_id = step_id
        self.source_name = source_name
        self.candidates = candidates


@dataclass(frozen=True, slots=True)
class OperationResolverRegistration:
    name: str
    selector: OperationResolverSelector
    resolver: OperationResolver
    description: str | None = None
    produced_kinds: tuple[str, ...] = ()


@dataclass(slots=True)
class OperationResolverRegistry:
    _registrations: list[OperationResolverRegistration] = field(default_factory=list)

    def register(self, registration: OperationResolverRegistration) -> "OperationResolverRegistry":
        if any(existing.name == registration.name for existing in self._registrations):
            raise ValueError(f"Operation resolver registration name already exists: {registration.name}")
        self._registrations.append(registration)
        return self

    @property
    def registrations(self) -> tuple[OperationResolverRegistration, ...]:
        return tuple(self._registrations)

    def names(self) -> tuple[str, ...]:
        return tuple(registration.name for registration in self._registrations)

    def matching_names(self, request: OperationResolveRequest) -> tuple[str, ...]:
        select_request = make_select_request(request.document, request.workflow, request.step, request.reference, request.source)
        names = [registration.name for registration in self._registrations if registration.selector.matches(select_request)]
        override = operation_resolver_override(request.step)
        if override is not None:
            names = [name for name in names if name == override]
        return tuple(names)

    async def resolve(self, request: OperationResolveRequest) -> ResolvedOperation:
        select_request = make_select_request(request.document, request.workflow, request.step, request.reference, request.source)
        matches = [registration for registration in self._registrations if registration.selector.matches(select_request)]
        override = operation_resolver_override(request.step)
        if override is not None:
            matches = [registration for registration in matches if registration.name == override]
        if not matches:
            raise OperationResolverNotFoundError(
                step_id=request.step.step_id,
                source_name=request.source.name,
                source_type=select_request.effective_source_type,
                reference=request.reference.raw_value,
            )
        if len(matches) > 1:
            raise AmbiguousOperationResolverError(request.step.step_id, request.source.name, tuple(match.name for match in matches))
        return await matches[0].resolver.resolve(request)

    def copy(self) -> "OperationResolverRegistry":
        copied = OperationResolverRegistry()
        copied._registrations.extend(self._registrations)
        return copied
