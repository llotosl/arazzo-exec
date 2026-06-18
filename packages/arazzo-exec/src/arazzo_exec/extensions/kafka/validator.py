from __future__ import annotations

from collections.abc import Sequence

from arazzo_exec.core.ast import Step
from arazzo_exec.core.extensions import ExtensionValidator
from arazzo_exec.core.validation import Diagnostic, DiagnosticSeverity

from .spec import KafkaStepSpec


class KafkaValidator(ExtensionValidator):
    def validate(self, target: object) -> Sequence[Diagnostic]:
        if isinstance(target, Step):
            raw = target.extensions.get("x-ae-kafka")
            if raw is not None and not isinstance(raw, dict):
                return [Diagnostic(code="AE-KAFKA001", severity=DiagnosticSeverity.ERROR, message="x-ae-kafka must be an object")]
            if raw is not None and target.action and str(target.action).lower() not in {"send", "receive"}:
                return [Diagnostic(code="AE-KAFKA002", severity=DiagnosticSeverity.ERROR, message="Kafka action must be send or receive")]
        if isinstance(target, KafkaStepSpec):
            diagnostics: list[Diagnostic] = []
            if target.bootstrap_servers is None and target.bootstrap_servers_env is None:
                diagnostics.append(
                    Diagnostic(
                        code="AE-KAFKA003",
                        severity=DiagnosticSeverity.WARNING,
                        message="x-ae-kafka should set bootstrapServers or bootstrapServersEnv; runtime will fall back to AE_KAFKA_BOOTSTRAP_SERVERS",
                    )
                )
            if target.group_id == "":
                diagnostics.append(Diagnostic(code="AE-KAFKA004", severity=DiagnosticSeverity.ERROR, message="x-ae-kafka.groupId must not be empty"))
            return diagnostics
        return []
