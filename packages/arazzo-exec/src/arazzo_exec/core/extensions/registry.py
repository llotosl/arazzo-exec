from __future__ import annotations

from dataclasses import dataclass, field

from arazzo_exec.core.auth import AuthProvider
from arazzo_exec.core.execution.resources import RuntimeResource
from arazzo_exec.core.executors.registry import (
    OutputMapperRegistration,
    StepAssertionRegistration,
    StepDecoratorRegistration,
    StepExecutorRegistration,
)
from arazzo_exec.core.expressions import ExpressionNamespace
from arazzo_exec.core.operations import OperationResolverRegistration, OperationResolverRegistry
from arazzo_exec.core.validation.validator import DocumentValidator

from .abc import ArazzoExtension
from .manifest import ExtensionManifest


@dataclass(slots=True)
class ExtensionRegistry:
    operation_resolvers: OperationResolverRegistry = field(default_factory=OperationResolverRegistry)
    step_executor_registrations: list[StepExecutorRegistration] = field(default_factory=list)
    step_decorator_registrations: list[StepDecoratorRegistration] = field(default_factory=list)
    step_assertion_registrations: list[StepAssertionRegistration] = field(default_factory=list)
    output_mapper_registrations: list[OutputMapperRegistration] = field(default_factory=list)
    validators: list[DocumentValidator] = field(default_factory=list)
    auth_providers: list[AuthProvider] = field(default_factory=list)
    runtime_resources: list[RuntimeResource] = field(default_factory=list)
    expression_namespaces: dict[str, ExpressionNamespace] = field(default_factory=dict)
    manifests: dict[str, ExtensionManifest] = field(default_factory=dict)
    known_extension_keys: set[str] = field(default_factory=set)

    def register_extension(self, extension: ArazzoExtension) -> "ExtensionRegistry":
        manifest = extension.manifest
        if manifest.name in self.manifests:
            raise ValueError(f"Extension already registered: {manifest.name}")
        extension.register(self)
        self.manifests[manifest.name] = manifest
        self.known_extension_keys.update(manifest.keys)
        return self

    def register_extensions(self, extensions: tuple[ArazzoExtension, ...]) -> "ExtensionRegistry":
        for extension in extensions:
            self.register_extension(extension)
        return self

    def register_operation_resolver(self, registration: OperationResolverRegistration) -> "ExtensionRegistry":
        self._ensure_registration_name_available(registration.name)
        self.operation_resolvers.register(registration)
        return self

    def register_step_executor(self, registration: StepExecutorRegistration) -> "ExtensionRegistry":
        self._ensure_registration_name_available(registration.name)
        self.step_executor_registrations.append(registration)
        return self

    def register_step_decorator(self, registration: StepDecoratorRegistration) -> "ExtensionRegistry":
        self._ensure_registration_name_available(registration.name)
        self.step_decorator_registrations.append(registration)
        return self

    def register_step_assertion(self, registration: StepAssertionRegistration) -> "ExtensionRegistry":
        self._ensure_registration_name_available(registration.name)
        self.step_assertion_registrations.append(registration)
        return self

    def register_output_mapper(self, registration: OutputMapperRegistration) -> "ExtensionRegistry":
        self._ensure_registration_name_available(registration.name)
        self.output_mapper_registrations.append(registration)
        return self

    def register_validator(self, validator: DocumentValidator) -> "ExtensionRegistry":
        self.validators.append(validator)
        return self

    def register_auth_provider(self, provider: AuthProvider) -> "ExtensionRegistry":
        self.auth_providers.append(provider)
        return self

    def register_runtime_resource(self, resource: RuntimeResource) -> "ExtensionRegistry":
        self.runtime_resources.append(resource)
        return self

    def register_expression_namespace(self, namespace: ExpressionNamespace) -> "ExtensionRegistry":
        self.expression_namespaces[namespace.name] = namespace
        return self

    def register_known_extension_key(self, key: str) -> "ExtensionRegistry":
        self.known_extension_keys.add(key)
        return self

    def register_known_extension_keys(self, keys: tuple[str, ...]) -> "ExtensionRegistry":
        self.known_extension_keys.update(keys)
        return self

    def knows_extension_key(self, key: str) -> bool:
        if key in self.known_extension_keys:
            return True
        for manifest in self.manifests.values():
            if key in manifest.keys:
                return True
        for registration in self.step_executor_registrations:
            selector = getattr(registration.selector, "field_name", None)
            if selector == key:
                return True
        for registration in self.step_decorator_registrations:
            selector = getattr(registration.selector, "field_name", None)
            if selector == key:
                return True
        for registration in self.step_assertion_registrations:
            selector = getattr(registration.selector, "field_name", None)
            if selector == key:
                return True
        for registration in self.output_mapper_registrations:
            selector = getattr(registration.selector, "field_name", None)
            if selector == key:
                return True
        return False

    def registration_names(self) -> tuple[str, ...]:
        names: list[str] = []
        names.extend(registration.name for registration in self.operation_resolvers.registrations)
        names.extend(registration.name for registration in self.step_executor_registrations)
        names.extend(registration.name for registration in self.step_decorator_registrations)
        names.extend(registration.name for registration in self.step_assertion_registrations)
        names.extend(registration.name for registration in self.output_mapper_registrations)
        return tuple(names)

    def _ensure_registration_name_available(self, name: str) -> None:
        if name in self.registration_names():
            raise ValueError(f"Extension registration name already exists: {name}")

    def copy(self) -> "ExtensionRegistry":
        copied = ExtensionRegistry()
        for registration in self.operation_resolvers.registrations:
            copied.operation_resolvers.register(registration)
        copied.step_executor_registrations.extend(self.step_executor_registrations)
        copied.step_decorator_registrations.extend(self.step_decorator_registrations)
        copied.step_assertion_registrations.extend(self.step_assertion_registrations)
        copied.output_mapper_registrations.extend(self.output_mapper_registrations)
        copied.validators.extend(self.validators)
        copied.auth_providers.extend(self.auth_providers)
        copied.runtime_resources.extend(self.runtime_resources)
        copied.expression_namespaces.update(self.expression_namespaces)
        copied.manifests.update(self.manifests)
        copied.known_extension_keys.update(self.known_extension_keys)
        return copied
