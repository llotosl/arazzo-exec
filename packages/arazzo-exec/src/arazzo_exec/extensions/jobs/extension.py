from __future__ import annotations

from dataclasses import dataclass

from arazzo_exec.core.executors import ExtensionFieldSelector, StepExecutorKind, StepExecutorRegistration
from arazzo_exec.core.extensions import ArazzoExtension, DataclassExtensionSpecLoader, ExtensionManifest, ExtensionRegistry

from .executor import JobStepExecutor
from .spec import JobStepSpec
from .validator import JobValidator


@dataclass(frozen=True, slots=True)
class JobExtension(ArazzoExtension):
    executor: JobStepExecutor = JobStepExecutor()

    @property
    def manifest(self) -> ExtensionManifest:
        return ExtensionManifest(
            name="arazzo_exec.jobs",
            version="1.0.0",
            keys=("x-ae-job",),
            package_extra="extensions",
            description="Execute local jobs and expose the $job runtime expression namespace.",
        )

    def register(self, registry: ExtensionRegistry) -> None:
        registry.register_step_executor(
            StepExecutorRegistration(
                name="jobs.local",
                kind=StepExecutorKind.EXTENSION_OPERATION,
                selector=ExtensionFieldSelector("x-ae-job"),
                executor=self.executor,
                spec_loader=DataclassExtensionSpecLoader("x-ae-job", JobStepSpec),
                validator=JobValidator(),
            )
        )
