from __future__ import annotations

from collections.abc import Sequence

from arazzo_exec.core.ast import ArazzoDocument, is_ae_extension_key, is_reserved_extension_key
from arazzo_exec.core.extensions.policy import ExtensionPolicy, UnknownExtensionMode
from arazzo_exec.core.extensions.registry import ExtensionRegistry

from .diagnostic import Diagnostic, DiagnosticSeverity
from .validator import DocumentValidator


class ExtensionPolicyValidator(DocumentValidator):
    def __init__(self, registry: ExtensionRegistry, policy: ExtensionPolicy | None = None) -> None:
        self._registry = registry
        self._policy = policy or ExtensionPolicy()

    def validate(self, target: object) -> Sequence[Diagnostic]:
        if not isinstance(target, ArazzoDocument):
            return []
        diagnostics: list[Diagnostic] = []
        for workflow_index, workflow in enumerate(target.workflows):
            for step_index, step in enumerate(workflow.steps):
                for key in step.extensions:
                    pointer = f"/workflows/{workflow_index}/steps/{step_index}/{key}"
                    if is_reserved_extension_key(key):
                        diagnostics.append(Diagnostic(code="AE012", severity=DiagnosticSeverity.ERROR, message=f"Reserved extension prefix is not allowed here: {key}", pointer=pointer))
                        continue
                    if self._registry.knows_extension_key(key):
                        continue
                    if is_ae_extension_key(key):
                        mode = self._policy.unknown_ae_x
                    else:
                        mode = self._policy.unknown_any_x
                    if mode == UnknownExtensionMode.ERROR:
                        diagnostics.append(Diagnostic(code="AE013", severity=DiagnosticSeverity.ERROR, message=f"Unknown extension key: {key}", pointer=pointer))
                    elif mode == UnknownExtensionMode.WARN:
                        diagnostics.append(Diagnostic(code="AE014", severity=DiagnosticSeverity.WARNING, message=f"Unknown extension key: {key}", pointer=pointer))
        return diagnostics
