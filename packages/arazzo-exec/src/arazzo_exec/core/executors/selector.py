from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass

from arazzo_exec.core.ast import ArazzoDocument, Step, Workflow
from arazzo_exec.core.operations import ResolvedOperation, parse_operation_path_ref


def source_name_from_ref(ref: str | None) -> str | None:
    if not ref or not ref.startswith("$sourceDescriptions."):
        return None
    rest = ref[len("$sourceDescriptions."):]
    if "#" in rest:
        source_name, _, _pointer = rest.partition("#")
        return source_name.rstrip(".") or None
    source_name, separator, _ = rest.partition(".")
    if not source_name or not separator:
        return None
    return source_name


def source_name_from_operation_path(
    ref: str | None,
    document: ArazzoDocument,
    step: Step | None = None,
    *,
    source_type: str | None = None,
) -> str | None:
    if not ref:
        return None
    try:
        source_name, _pointer = parse_operation_path_ref(ref, document, step)
    except Exception:  # noqa: BLE001 - compatibility helper used by diagnostics.
        return None
    if source_name is None:
        return None
    if source_type is None:
        return source_name
    try:
        return source_name if document.source_by_name(source_name).type == source_type else None
    except KeyError:
        return source_name


@dataclass(frozen=True, slots=True)
class StepExecutorResolveContext:
    document: ArazzoDocument
    workflow: Workflow | None
    step: Step
    resolved_operation: ResolvedOperation | None = None


class StepExecutorSelector(ABC):
    @abstractmethod
    def matches(self, step: Step, document: ArazzoDocument) -> bool:
        raise NotImplementedError

    def matches_context(self, context: StepExecutorResolveContext) -> bool:
        return self.matches(context.step, context.document)

    def describe(self) -> str:
        return self.__class__.__name__


@dataclass(frozen=True, slots=True)
class ExtensionFieldSelector(StepExecutorSelector):
    field_name: str

    def matches(self, step: Step, document: ArazzoDocument) -> bool:
        del document
        return self.field_name in step.extensions

    def describe(self) -> str:
        return f"extension:{self.field_name}"


@dataclass(frozen=True, slots=True)
class ResolvedOperationKindSelector(StepExecutorSelector):
    kind: str

    def matches(self, step: Step, document: ArazzoDocument) -> bool:
        del step, document
        return False

    def matches_context(self, context: StepExecutorResolveContext) -> bool:
        return context.resolved_operation is not None and context.resolved_operation.kind == self.kind

    def describe(self) -> str:
        return f"resolved-operation:{self.kind}"


@dataclass(frozen=True, slots=True)
class ResolvedOperationSourceTypeSelector(StepExecutorSelector):
    source_type: str

    def matches(self, step: Step, document: ArazzoDocument) -> bool:
        del step, document
        return False

    def matches_context(self, context: StepExecutorResolveContext) -> bool:
        return context.resolved_operation is not None and context.resolved_operation.source_type == self.source_type

    def describe(self) -> str:
        return f"resolved-source:{self.source_type}"


@dataclass(frozen=True, slots=True)
class AsyncApiProtocolSelector(StepExecutorSelector):
    protocol: str

    def matches(self, step: Step, document: ArazzoDocument) -> bool:
        del step, document
        return False

    def matches_context(self, context: StepExecutorResolveContext) -> bool:
        operation = context.resolved_operation
        if operation is None or operation.kind not in {"asyncapi.operation", "asyncapi.channel"}:
            return False
        protocols = getattr(operation.metadata, "protocols", ())
        return self.protocol.lower() in {str(item).lower() for item in protocols}

    def describe(self) -> str:
        return f"asyncapi-protocol:{self.protocol}"


@dataclass(frozen=True, slots=True)
class AndStepExecutorSelector(StepExecutorSelector):
    selectors: tuple[StepExecutorSelector, ...]

    def __init__(self, *selectors: StepExecutorSelector) -> None:
        object.__setattr__(self, "selectors", tuple(selectors))

    def matches(self, step: Step, document: ArazzoDocument) -> bool:
        return all(selector.matches(step, document) for selector in self.selectors)

    def matches_context(self, context: StepExecutorResolveContext) -> bool:
        return all(selector.matches_context(context) for selector in self.selectors)

    def describe(self) -> str:
        return " and ".join(selector.describe() for selector in self.selectors)


@dataclass(frozen=True, slots=True)
class OrStepExecutorSelector(StepExecutorSelector):
    selectors: tuple[StepExecutorSelector, ...]

    def __init__(self, *selectors: StepExecutorSelector) -> None:
        object.__setattr__(self, "selectors", tuple(selectors))

    def matches(self, step: Step, document: ArazzoDocument) -> bool:
        return any(selector.matches(step, document) for selector in self.selectors)

    def matches_context(self, context: StepExecutorResolveContext) -> bool:
        return any(selector.matches_context(context) for selector in self.selectors)

    def describe(self) -> str:
        return " or ".join(selector.describe() for selector in self.selectors)


@dataclass(frozen=True, slots=True)
class SourceTypeOperationSelector(StepExecutorSelector):
    source_type: str
    allow_operation_path: bool = False

    def matches(self, step: Step, document: ArazzoDocument) -> bool:
        source_name: str | None = None
        if step.operation_id is not None:
            source_name = source_name_from_ref(step.operation_id)
        elif self.allow_operation_path and step.operation_path is not None:
            source_name = source_name_from_operation_path(step.operation_path, document, step=step, source_type=self.source_type)
        elif self.allow_operation_path and step.channel_path is not None:
            source_name = source_name_from_operation_path(step.channel_path, document, step=step, source_type=self.source_type)
        if source_name is None:
            return False
        try:
            return document.source_by_name(source_name).type == self.source_type
        except KeyError:
            return False

    def matches_context(self, context: StepExecutorResolveContext) -> bool:
        if context.resolved_operation is not None:
            return context.resolved_operation.source_type == self.source_type
        return self.matches(context.step, context.document)

    def describe(self) -> str:
        return f"source:{self.source_type}:operationId|operationPath|channelPath"


class OpenApiOperationSelector(SourceTypeOperationSelector):
    def __init__(self) -> None:
        super().__init__("openapi", allow_operation_path=True)

    def matches_context(self, context: StepExecutorResolveContext) -> bool:
        if context.resolved_operation is not None:
            return context.resolved_operation.kind == "openapi.http"
        return self.matches(context.step, context.document)

    def describe(self) -> str:
        return "openapi:operationId|operationPath"


class AsyncApiOperationSelector(SourceTypeOperationSelector):
    def __init__(self) -> None:
        super().__init__("asyncapi", allow_operation_path=True)

    def matches_context(self, context: StepExecutorResolveContext) -> bool:
        if context.resolved_operation is not None:
            return context.resolved_operation.kind in {"asyncapi.operation", "asyncapi.channel"}
        return self.matches(context.step, context.document)

    def describe(self) -> str:
        return "asyncapi:resolved-operation|channel"


@dataclass(frozen=True, slots=True)
class AsyncApiChannelSelector(StepExecutorSelector):
    def matches(self, step: Step, document: ArazzoDocument) -> bool:
        source_name = source_name_from_ref(step.channel_path)
        if source_name is None:
            return False
        try:
            return document.source_by_name(source_name).type == "asyncapi"
        except KeyError:
            return False

    def matches_context(self, context: StepExecutorResolveContext) -> bool:
        if context.resolved_operation is not None:
            return context.resolved_operation.kind == "asyncapi.channel"
        return self.matches(context.step, context.document)

    def describe(self) -> str:
        return "asyncapi:resolved-channel"


class WorkflowReferenceSelector(StepExecutorSelector):
    def matches(self, step: Step, document: ArazzoDocument) -> bool:
        del document
        return step.workflow_id is not None

    def describe(self) -> str:
        return "workflowId"
