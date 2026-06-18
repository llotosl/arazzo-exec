from __future__ import annotations

from collections.abc import Mapping, Sequence

from arazzo_exec.core.ast import Step
from arazzo_exec.core.extensions import ExtensionValidator
from arazzo_exec.core.validation import Diagnostic, DiagnosticSeverity

from .spec import RetrySpec, TimeoutSpec


class RuntimeControlsValidator(ExtensionValidator):
    def validate(self, target: object) -> Sequence[Diagnostic]:
        if isinstance(target, TimeoutSpec):
            if target.timeout_seconds <= 0:
                return [Diagnostic(code="AE-RUNTIME006", severity=DiagnosticSeverity.ERROR, message="x-ae-timeout must be positive")]
            return []
        if isinstance(target, RetrySpec):
            diagnostics: list[Diagnostic] = []
            if target.limit < 0:
                diagnostics.append(Diagnostic(code="AE-RUNTIME007", severity=DiagnosticSeverity.ERROR, message="x-ae-retry.limit must be >= 0"))
            if target.delay_ms < 0:
                diagnostics.append(Diagnostic(code="AE-RUNTIME008", severity=DiagnosticSeverity.ERROR, message="x-ae-retry.delayMs must be >= 0"))
            return diagnostics
        if not isinstance(target, Step):
            return []
        diagnostics: list[Diagnostic] = []
        timeout = target.extensions.get("x-ae-timeout")
        if timeout is not None and not isinstance(timeout, Mapping):
            diagnostics.append(Diagnostic(code="AE-RUNTIME001", severity=DiagnosticSeverity.ERROR, message="x-ae-timeout must be an object", pointer=""))
        retry = target.extensions.get("x-ae-retry")
        if retry is not None and not isinstance(retry, Mapping):
            diagnostics.append(Diagnostic(code="AE-RUNTIME002", severity=DiagnosticSeverity.ERROR, message="x-ae-retry must be an object", pointer=""))
        outputs = target.extensions.get("x-ae-outputs")
        if outputs is not None and not isinstance(outputs, Mapping):
            diagnostics.append(Diagnostic(code="AE-RUNTIME003", severity=DiagnosticSeverity.ERROR, message="x-ae-outputs must be an object", pointer=""))
        success_criteria = target.extensions.get("x-ae-successCriteria")
        if success_criteria is not None and not isinstance(success_criteria, (list, tuple, Mapping)):
            diagnostics.append(Diagnostic(code="AE-RUNTIME004", severity=DiagnosticSeverity.ERROR, message="x-ae-successCriteria must be an object or list", pointer=""))
        assertions = target.extensions.get("x-ae-assert")
        if assertions is not None and not isinstance(assertions, (list, tuple, Mapping)):
            diagnostics.append(Diagnostic(code="AE-RUNTIME005", severity=DiagnosticSeverity.ERROR, message="x-ae-assert must be an object or list", pointer=""))
        return diagnostics
