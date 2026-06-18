from __future__ import annotations

from collections.abc import Sequence

from arazzo_exec.core.ast import Step
from arazzo_exec.core.extensions import ExtensionValidator
from arazzo_exec.core.validation import Diagnostic, DiagnosticSeverity

from .spec import DbStepSpec


class DbValidator(ExtensionValidator):
    def validate(self, target: object) -> Sequence[Diagnostic]:
        if isinstance(target, Step):
            raw = target.extensions.get("x-ae-db")
            if isinstance(raw, dict) and not any(key in raw for key in ("sql", "queryOne", "queryMany", "execute")):
                return [Diagnostic(code="AE-DB001", severity=DiagnosticSeverity.ERROR, message="x-ae-db requires sql, queryOne, queryMany, or execute")]
        if isinstance(target, DbStepSpec) and not any((target.sql, target.query_one, target.query_many, target.execute)):
            return [Diagnostic(code="AE-DB001", severity=DiagnosticSeverity.ERROR, message="x-ae-db requires sql, queryOne, queryMany, or execute")]
        return []
