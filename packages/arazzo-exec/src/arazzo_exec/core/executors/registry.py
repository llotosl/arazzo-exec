from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum

from arazzo_exec.core.extensions.abc import ExtensionSpecLoader, ExtensionValidator, OutputMapper, StepAssertion, StepDecorator, StepExecutor

from .selector import StepExecutorSelector


class StepExecutorKind(StrEnum):
    STANDARD_OPERATION = "standard_operation"
    EXTENSION_OPERATION = "extension_operation"
    NESTED_WORKFLOW = "nested_workflow"


@dataclass(frozen=True, slots=True)
class StepExecutorRegistration:
    name: str
    kind: StepExecutorKind
    selector: StepExecutorSelector
    executor: StepExecutor
    spec_loader: ExtensionSpecLoader | None = None
    validator: ExtensionValidator | None = None


@dataclass(frozen=True, slots=True)
class StepDecoratorRegistration:
    name: str
    selector: StepExecutorSelector
    decorator: StepDecorator
    spec_loader: ExtensionSpecLoader | None = None
    validator: ExtensionValidator | None = None


@dataclass(frozen=True, slots=True)
class StepAssertionRegistration:
    name: str
    selector: StepExecutorSelector
    assertion: StepAssertion
    spec_loader: ExtensionSpecLoader | None = None
    validator: ExtensionValidator | None = None


@dataclass(frozen=True, slots=True)
class OutputMapperRegistration:
    name: str
    selector: StepExecutorSelector
    mapper: OutputMapper
    spec_loader: ExtensionSpecLoader | None = None
    validator: ExtensionValidator | None = None


@dataclass(frozen=True, slots=True)
class StepExecutorBinding:
    registration: StepExecutorRegistration
    spec: object | None


@dataclass(frozen=True, slots=True)
class StepDecoratorBinding:
    registration: StepDecoratorRegistration
    spec: object | None


@dataclass(frozen=True, slots=True)
class StepAssertionBinding:
    registration: StepAssertionRegistration
    spec: object | None


@dataclass(frozen=True, slots=True)
class OutputMapperBinding:
    registration: OutputMapperRegistration
    spec: object | None
