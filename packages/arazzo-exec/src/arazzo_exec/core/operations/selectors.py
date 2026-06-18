from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass

from arazzo_exec.core.ast import ArazzoDocument, SourceDescription, Step, Workflow

from .reference import OperationReference, OperationReferenceKind, effective_source_type


@dataclass(frozen=True, slots=True)
class OperationResolverSelectRequest:
    document: ArazzoDocument
    workflow: Workflow
    step: Step
    reference: OperationReference
    source: SourceDescription
    effective_source_type: str


class OperationResolverSelector(ABC):
    @abstractmethod
    def matches(self, request: OperationResolverSelectRequest) -> bool:
        raise NotImplementedError

    def describe(self) -> str:
        return self.__class__.__name__


@dataclass(frozen=True, slots=True)
class SourceTypeOperationResolverSelector(OperationResolverSelector):
    source_type: str

    def matches(self, request: OperationResolverSelectRequest) -> bool:
        return request.effective_source_type == self.source_type

    def describe(self) -> str:
        return f"source:{self.source_type}"


@dataclass(frozen=True, slots=True)
class SourceTypeAndReferenceKindSelector(OperationResolverSelector):
    source_type: str
    reference_kind: OperationReferenceKind

    def matches(self, request: OperationResolverSelectRequest) -> bool:
        return request.effective_source_type == self.source_type and request.reference.kind == self.reference_kind

    def describe(self) -> str:
        return f"source:{self.source_type}:{self.reference_kind.value}"


def make_select_request(document: ArazzoDocument, workflow: Workflow, step: Step, reference: OperationReference, source: SourceDescription) -> OperationResolverSelectRequest:
    return OperationResolverSelectRequest(
        document=document,
        workflow=workflow,
        step=step,
        reference=reference,
        source=source,
        effective_source_type=effective_source_type(source),
    )
