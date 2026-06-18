from __future__ import annotations

from dataclasses import dataclass

from arazzo_exec.core.executors import ExtensionFieldSelector, StepExecutorKind, StepExecutorRegistration
from arazzo_exec.core.extensions import ArazzoExtension, DataclassExtensionSpecLoader, ExtensionManifest, ExtensionRegistry

from .executor import TemporalStepExecutor
from .spec import TemporalStepSpec
from .validator import TemporalValidator


@dataclass(frozen=True, slots=True)
class TemporalExtension(ArazzoExtension):
    executor: TemporalStepExecutor = TemporalStepExecutor()

    @property
    def manifest(self) -> ExtensionManifest:
        return ExtensionManifest(
            name="arazzo_exec.temporal",
            version="1.0.0",
            keys=("x-ae-temporal",),
            package_extra="temporal",
            description="Temporal workflow/activity execution for x-ae-temporal steps.",
        )

    def register(self, registry: ExtensionRegistry) -> None:
        registry.register_step_executor(
            StepExecutorRegistration(
                name="temporal.run",
                kind=StepExecutorKind.EXTENSION_OPERATION,
                selector=ExtensionFieldSelector("x-ae-temporal"),
                executor=self.executor,
                spec_loader=DataclassExtensionSpecLoader("x-ae-temporal", TemporalStepSpec),
                validator=TemporalValidator(),
            )
        )
