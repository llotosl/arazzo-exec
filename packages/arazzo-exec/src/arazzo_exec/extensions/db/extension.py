from __future__ import annotations

from dataclasses import dataclass, field

from arazzo_exec.core.executors import ExtensionFieldSelector, StepAssertionRegistration, StepExecutorKind, StepExecutorRegistration
from arazzo_exec.core.extensions import ArazzoExtension, DataclassExtensionSpecLoader, ExtensionManifest, ExtensionRegistry

from .assertions import DbStepAssertion
from .executor import DbStepExecutor
from .resources import DatabaseResource
from .spec import DbAssertSpec, DbStepSpec
from .validator import DbValidator


@dataclass(frozen=True, slots=True)
class DbExtension(ArazzoExtension):
    executor: DbStepExecutor = DbStepExecutor()
    assertion: DbStepAssertion = DbStepAssertion()
    resource: DatabaseResource = field(default_factory=DatabaseResource)

    @property
    def manifest(self) -> ExtensionManifest:
        return ExtensionManifest(
            name="arazzo_exec.db",
            version="1.0.0",
            keys=("x-ae-db", "x-ae-db-assert"),
            package_extra="db",
            description="Database query/assert execution for x-ae-db steps and x-ae-db-assert post-step assertions.",
        )

    def register(self, registry: ExtensionRegistry) -> None:
        registry.register_runtime_resource(self.resource)
        registry.register_step_executor(
            StepExecutorRegistration(
                name="db.query",
                kind=StepExecutorKind.EXTENSION_OPERATION,
                selector=ExtensionFieldSelector("x-ae-db"),
                executor=self.executor,
                spec_loader=DataclassExtensionSpecLoader("x-ae-db", DbStepSpec),
                validator=DbValidator(),
            )
        )
        registry.register_step_assertion(
            StepAssertionRegistration(
                name="db.assert",
                selector=ExtensionFieldSelector("x-ae-db-assert"),
                assertion=self.assertion,
                spec_loader=DataclassExtensionSpecLoader("x-ae-db-assert", DbAssertSpec),
                validator=DbValidator(),
            )
        )
