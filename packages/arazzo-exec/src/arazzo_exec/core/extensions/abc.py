from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Mapping, Sequence
from typing import TYPE_CHECKING, Any, Callable, Awaitable

from arazzo_exec.core.execution.result import AssertionResult, StepResult
from arazzo_exec.core.validation.diagnostic import Diagnostic

from .manifest import ExtensionManifest

if TYPE_CHECKING:  # pragma: no cover
    from arazzo_exec.core.ast import Step
    from arazzo_exec.core.execution.request import StepExecutionRequest
    from .registry import ExtensionRegistry

StepExecutorCallable = Callable[["StepExecutionRequest"], Awaitable[StepResult]]


class ArazzoExtension(ABC):
    @property
    @abstractmethod
    def manifest(self) -> ExtensionManifest:
        raise NotImplementedError

    @abstractmethod
    def register(self, registry: "ExtensionRegistry") -> None:
        raise NotImplementedError


class ExtensionSpecLoader(ABC):
    @abstractmethod
    def load(self, step: "Step") -> object | None:
        raise NotImplementedError


class StepExecutor(ABC):
    @abstractmethod
    async def execute(self, request: "StepExecutionRequest", spec: object | None) -> StepResult:
        raise NotImplementedError


class StepDecorator(ABC):
    @abstractmethod
    async def execute(self, request: "StepExecutionRequest", spec: object, next_executor: StepExecutorCallable) -> StepResult:
        raise NotImplementedError


class StepAssertion(ABC):
    @abstractmethod
    async def assert_after(self, request: "StepExecutionRequest", spec: object, result: StepResult) -> AssertionResult:
        raise NotImplementedError


class OutputMapper(ABC):
    @abstractmethod
    async def map_outputs(self, request: "StepExecutionRequest", spec: object, result: StepResult) -> Mapping[str, Any]:
        raise NotImplementedError


class ExtensionValidator(ABC):
    @abstractmethod
    def validate(self, target: object) -> Sequence[Diagnostic]:
        raise NotImplementedError
