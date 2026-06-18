from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field

from arazzo_exec.core.ast import ArazzoDocument
from arazzo_exec.core.extensions import ExtensionPolicy, ExtensionRegistry

from .diagnostic import Diagnostic
from .document_validator import StructuralDocumentValidator
from .execution_validator import ExecutionProfileValidator
from .extension_validator import ExtensionPolicyValidator
from .validator import DocumentValidator


@dataclass(frozen=True, slots=True)
class ValidationResult:
    diagnostics: tuple[Diagnostic, ...] = field(default_factory=tuple)

    @property
    def ok(self) -> bool:
        return not any(diagnostic.is_error for diagnostic in self.diagnostics)

    @property
    def errors(self) -> tuple[Diagnostic, ...]:
        return tuple(diagnostic for diagnostic in self.diagnostics if diagnostic.is_error)


class ValidationPipeline:
    def __init__(self, validators: Sequence[DocumentValidator]) -> None:
        self._validators = tuple(validators)

    def validate(self, document: ArazzoDocument) -> ValidationResult:
        diagnostics: list[Diagnostic] = []
        for validator in self._validators:
            diagnostics.extend(validator.validate(document))
        return ValidationResult(tuple(diagnostics))



def build_validation_pipeline(registry: ExtensionRegistry, *, policy: ExtensionPolicy | None = None) -> ValidationPipeline:
    return ValidationPipeline((StructuralDocumentValidator(), ExtensionPolicyValidator(registry, policy), ExecutionProfileValidator(registry), *tuple(registry.validators)))
