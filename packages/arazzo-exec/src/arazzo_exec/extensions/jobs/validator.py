from __future__ import annotations

from collections.abc import Sequence

from arazzo_exec.core.ast import Step
from arazzo_exec.core.extensions import ExtensionValidator
from arazzo_exec.core.validation import Diagnostic, DiagnosticSeverity

from .spec import JobStepSpec


class JobValidator(ExtensionValidator):
    def validate(self, target: object) -> Sequence[Diagnostic]:
        if isinstance(target, Step):
            raw = target.extensions.get("x-ae-job")
            if raw is None:
                return []
            if not isinstance(raw, dict):
                return [Diagnostic(code="AE-JOB001", severity=DiagnosticSeverity.ERROR, message="x-ae-job must be an object")]
            command = raw.get("command")
            if not isinstance(command, (list, tuple)) or not command:
                return [Diagnostic(code="AE-JOB002", severity=DiagnosticSeverity.ERROR, message="x-ae-job.command must be a non-empty list")]
        if isinstance(target, JobStepSpec):
            diagnostics: list[Diagnostic] = []
            if not target.command:
                diagnostics.append(Diagnostic(code="AE-JOB002", severity=DiagnosticSeverity.ERROR, message="x-ae-job.command must be a non-empty list"))
            if target.timeout_ms <= 0:
                diagnostics.append(Diagnostic(code="AE-JOB003", severity=DiagnosticSeverity.ERROR, message="x-ae-job.timeoutMs must be positive"))
            return diagnostics
        return []
