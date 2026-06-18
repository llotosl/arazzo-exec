from __future__ import annotations

from collections.abc import Sequence

from arazzo_exec.core.ast import Step
from arazzo_exec.core.extensions import ExtensionValidator
from arazzo_exec.core.validation import Diagnostic, DiagnosticSeverity

from .spec import TemporalStepSpec


class TemporalValidator(ExtensionValidator):
    def validate(self, target: object) -> Sequence[Diagnostic]:
        if isinstance(target, Step):
            raw = target.extensions.get("x-ae-temporal")
            if raw is not None and not isinstance(raw, dict):
                return [Diagnostic(code="AE-TEMPORAL001", severity=DiagnosticSeverity.ERROR, message="x-ae-temporal must be an object")]
        if isinstance(target, TemporalStepSpec):
            diagnostics: list[Diagnostic] = []
            action = target.action or ("runWorkflow" if target.workflow else "runActivity" if target.activity else None)
            if action not in {"runWorkflow", "runActivity"}:
                diagnostics.append(Diagnostic(code="AE-TEMPORAL002", severity=DiagnosticSeverity.ERROR, message="x-ae-temporal.action must be runWorkflow or runActivity"))
            if action == "runWorkflow" and not target.workflow:
                diagnostics.append(Diagnostic(code="AE-TEMPORAL003", severity=DiagnosticSeverity.ERROR, message="x-ae-temporal.workflow is required for runWorkflow"))
            if action == "runActivity" and not target.activity:
                diagnostics.append(Diagnostic(code="AE-TEMPORAL004", severity=DiagnosticSeverity.ERROR, message="x-ae-temporal.activity is required for runActivity"))
            if target.timeout_ms <= 0:
                diagnostics.append(Diagnostic(code="AE-TEMPORAL005", severity=DiagnosticSeverity.ERROR, message="x-ae-temporal.timeoutMs must be positive"))
            return diagnostics
        return []
