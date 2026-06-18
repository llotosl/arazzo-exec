from __future__ import annotations

from dataclasses import dataclass, field

from arazzo_exec.core.executors import AsyncApiOperationSelector, StepExecutorKind, StepExecutorRegistration
from arazzo_exec.core.extensions import ArazzoExtension, ExtensionManifest, ExtensionRegistry

from .broker import InMemoryAsyncApiBroker
from .executor import InMemoryAsyncApiStepExecutor


@dataclass(slots=True)
class InMemoryAsyncApiExtension(ArazzoExtension):
    broker: InMemoryAsyncApiBroker = field(default_factory=InMemoryAsyncApiBroker)

    @property
    def manifest(self) -> ExtensionManifest:
        return ExtensionManifest(
            name="arazzo_exec.asyncapi.in_memory",
            version="1.0.0",
            keys=("x-ae-asyncapi",),
            package_extra="extensions",
            description="In-memory AsyncAPI send/receive executor for local tests and SDK usage.",
        )

    def register(self, registry: ExtensionRegistry) -> None:
        executor = InMemoryAsyncApiStepExecutor(self.broker)
        registry.register_step_executor(
            StepExecutorRegistration(
                name="asyncapi.in_memory",
                kind=StepExecutorKind.STANDARD_OPERATION,
                selector=AsyncApiOperationSelector(),
                executor=executor,
            )
        )
        registry.register_known_extension_key("x-ae-asyncapi")
