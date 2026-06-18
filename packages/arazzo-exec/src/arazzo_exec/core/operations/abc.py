from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING

from arazzo_exec.core.ast import ArazzoDocument, SourceDescription, Step, Workflow
from arazzo_exec.core.errors import ArazzoExecutionError
from arazzo_exec.core.io import LoadedSourceDocument
from arazzo_exec.core.security import source_policy_error

from .reference import OperationReference
from .resolved import ResolvedOperation

if TYPE_CHECKING:  # pragma: no cover
    from arazzo_exec.core.execution.services import RuntimeServices
    from arazzo_exec.core.io import SourceIndex


@dataclass(frozen=True, slots=True)
class OperationResolveRequest:
    document: ArazzoDocument
    workflow: Workflow
    step: Step
    reference: OperationReference
    source: SourceDescription
    source_index: "SourceIndex"
    services: "RuntimeServices"

    async def load_source(self) -> LoadedSourceDocument:
        if not self.source_index.contains(self.source.name):
            policy_error = source_policy_error(self.source.url, self.services.security_policy)
            if policy_error is not None:
                raise ArazzoExecutionError(f"Security policy denied source URL {self.source.url!r}: {policy_error}")
            base_path = self.document.path.parent if self.document.path else None
            self.source_index.add(await self.services.source_loader.load(self.source, base_path=base_path))
        return self.source_index.get(self.source.name)


class OperationResolver(ABC):
    @abstractmethod
    async def resolve(self, request: OperationResolveRequest) -> ResolvedOperation:
        raise NotImplementedError
