from __future__ import annotations

from .base import ArazzoExecutionError


class StepExecutorNotFoundError(ArazzoExecutionError):
    def __init__(self, step_id: str) -> None:
        super().__init__(f"No step executor registered for step {step_id!r}")
        self.step_id = step_id


class AmbiguousStepExecutorError(ArazzoExecutionError):
    def __init__(self, step_id: str, executor_names: list[str]) -> None:
        super().__init__(f"Ambiguous step executor for step {step_id!r}: {', '.join(executor_names)}")
        self.step_id = step_id
        self.executor_names = executor_names


class OperationResolverNotFoundError(ArazzoExecutionError):
    def __init__(self, step_id: str, source_name: str | None, source_type: str | None, reference: str) -> None:
        source = source_name if source_name is not None else "<unresolved>"
        effective_type = source_type if source_type is not None else "<unknown>"
        super().__init__(
            f"No operation resolver registered for step {step_id!r}, source {source!r} "
            f"of type {effective_type!r}, reference {reference!r}"
        )
        self.step_id = step_id
        self.source_name = source_name
        self.source_type = source_type
        self.reference = reference


class AmbiguousOperationResolverError(ArazzoExecutionError):
    def __init__(self, step_id: str, resolver_names: list[str]) -> None:
        super().__init__(f"Ambiguous operation resolver for step {step_id!r}: {', '.join(resolver_names)}")
        self.step_id = step_id
        self.resolver_names = resolver_names


__all__ = [
    "ArazzoExecutionError",
    "AmbiguousOperationResolverError",
    "AmbiguousStepExecutorError",
    "OperationResolverNotFoundError",
    "StepExecutorNotFoundError",
]
