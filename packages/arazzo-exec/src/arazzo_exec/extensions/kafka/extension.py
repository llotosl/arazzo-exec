from __future__ import annotations

from dataclasses import dataclass

from arazzo_exec.core.executors import ExtensionFieldSelector, StepExecutorKind, StepExecutorRegistration
from arazzo_exec.core.extensions import ArazzoExtension, DataclassExtensionSpecLoader, ExtensionManifest, ExtensionRegistry

from .executor import KafkaAsyncApiStepExecutor
from .spec import KafkaStepSpec
from .validator import KafkaValidator


@dataclass(frozen=True, slots=True)
class KafkaExtension(ArazzoExtension):
    executor: KafkaAsyncApiStepExecutor = KafkaAsyncApiStepExecutor()

    @property
    def manifest(self) -> ExtensionManifest:
        return ExtensionManifest(
            name="arazzo_exec.kafka",
            version="1.0.0",
            keys=("x-ae-kafka",),
            package_extra="kafka",
            description="Kafka-backed AsyncAPI send/receive executor. Use x-ae-executor: kafka.asyncapi when another AsyncAPI executor is also registered.",
        )

    def register(self, registry: ExtensionRegistry) -> None:
        registry.register_step_executor(
            StepExecutorRegistration(
                name="kafka.asyncapi",
                kind=StepExecutorKind.STANDARD_OPERATION,
                selector=ExtensionFieldSelector("x-ae-kafka"),
                executor=self.executor,
                spec_loader=DataclassExtensionSpecLoader("x-ae-kafka", KafkaStepSpec),
                validator=KafkaValidator(),
            )
        )
