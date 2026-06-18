from __future__ import annotations

from dataclasses import dataclass

from arazzo_exec.core.executors import ExtensionFieldSelector, OutputMapperRegistration, StepAssertionRegistration, StepDecoratorRegistration
from arazzo_exec.core.extensions import ArazzoExtension, DataclassExtensionSpecLoader, ExtensionManifest, ExtensionRegistry, RawExtensionSpecLoader

from .assertions import CriteriaAssertion
from .decorators import RetryDecorator, TimeoutDecorator
from .outputs import ExpressionOutputMapper
from .spec import RetrySpec, TimeoutSpec
from .validator import RuntimeControlsValidator


@dataclass(frozen=True, slots=True)
class RuntimeControlsExtension(ArazzoExtension):
    @property
    def manifest(self) -> ExtensionManifest:
        return ExtensionManifest(
            name="arazzo_exec.runtime_controls",
            version="1.0.0",
            keys=("x-ae-timeout", "x-ae-retry", "x-ae-successCriteria", "x-ae-assert", "x-ae-outputs"),
            package_extra=None,
            description="Runtime controls, expression outputs, and generic assertions.",
        )

    def register(self, registry: ExtensionRegistry) -> None:
        registry.register_step_decorator(
            StepDecoratorRegistration(
                name="runtime.timeout",
                selector=ExtensionFieldSelector("x-ae-timeout"),
                decorator=TimeoutDecorator(),
                spec_loader=DataclassExtensionSpecLoader("x-ae-timeout", TimeoutSpec),
                validator=RuntimeControlsValidator(),
            )
        )
        registry.register_step_decorator(
            StepDecoratorRegistration(
                name="runtime.retry",
                selector=ExtensionFieldSelector("x-ae-retry"),
                decorator=RetryDecorator(),
                spec_loader=DataclassExtensionSpecLoader("x-ae-retry", RetrySpec),
                validator=RuntimeControlsValidator(),
            )
        )
        registry.register_step_assertion(
            StepAssertionRegistration(
                name="runtime.successCriteria",
                selector=ExtensionFieldSelector("x-ae-successCriteria"),
                assertion=CriteriaAssertion("runtime.successCriteria"),
                spec_loader=RawExtensionSpecLoader("x-ae-successCriteria"),
                validator=RuntimeControlsValidator(),
            )
        )
        registry.register_step_assertion(
            StepAssertionRegistration(
                name="runtime.assert",
                selector=ExtensionFieldSelector("x-ae-assert"),
                assertion=CriteriaAssertion("runtime.assert"),
                spec_loader=RawExtensionSpecLoader("x-ae-assert"),
                validator=RuntimeControlsValidator(),
            )
        )
        registry.register_output_mapper(
            OutputMapperRegistration(
                name="runtime.outputs",
                selector=ExtensionFieldSelector("x-ae-outputs"),
                mapper=ExpressionOutputMapper(),
                spec_loader=RawExtensionSpecLoader("x-ae-outputs"),
                validator=RuntimeControlsValidator(),
            )
        )
        registry.register_validator(RuntimeControlsValidator())
