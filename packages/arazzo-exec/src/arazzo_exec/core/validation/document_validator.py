from __future__ import annotations

from collections.abc import Sequence

from arazzo_exec.core.ast import ArazzoDocument, is_reserved_extension_key

from .diagnostic import Diagnostic, DiagnosticSeverity
from .validator import DocumentValidator


class StructuralDocumentValidator(DocumentValidator):
    def validate(self, target: object) -> Sequence[Diagnostic]:
        if not isinstance(target, ArazzoDocument):
            return [Diagnostic(code="AE000", severity=DiagnosticSeverity.ERROR, message="Expected ArazzoDocument")]
        diagnostics: list[Diagnostic] = []
        if target.arazzo not in {"1.1.0", "1.0.1", "1.0.0"}:
            diagnostics.append(Diagnostic(code="AE001", severity=DiagnosticSeverity.ERROR, message=f"Unsupported Arazzo version: {target.arazzo}", pointer="/arazzo"))
        if not target.source_descriptions:
            diagnostics.append(Diagnostic(code="AE002", severity=DiagnosticSeverity.ERROR, message="Arazzo document must contain sourceDescriptions", pointer="/sourceDescriptions"))
        if not target.workflows:
            diagnostics.append(Diagnostic(code="AE003", severity=DiagnosticSeverity.ERROR, message="Arazzo document must contain workflows", pointer="/workflows"))
        workflow_ids: set[str] = set()
        for workflow_index, workflow in enumerate(target.workflows):
            if not workflow.workflow_id:
                diagnostics.append(Diagnostic(code="AE004", severity=DiagnosticSeverity.ERROR, message="Workflow must have workflowId", pointer=f"/workflows/{workflow_index}/workflowId"))
            if workflow.workflow_id in workflow_ids:
                diagnostics.append(Diagnostic(code="AE005", severity=DiagnosticSeverity.ERROR, message=f"Duplicate workflowId: {workflow.workflow_id}", pointer=f"/workflows/{workflow_index}/workflowId"))
            workflow_ids.add(workflow.workflow_id)
            step_ids: set[str] = set()
            for step_index, step in enumerate(workflow.steps):
                if not step.step_id:
                    diagnostics.append(Diagnostic(code="AE006", severity=DiagnosticSeverity.ERROR, message="Step must have stepId", pointer=f"/workflows/{workflow_index}/steps/{step_index}/stepId"))
                if step.step_id in step_ids:
                    diagnostics.append(Diagnostic(code="AE007", severity=DiagnosticSeverity.ERROR, message=f"Duplicate stepId: {step.step_id}", pointer=f"/workflows/{workflow_index}/steps/{step_index}/stepId"))
                step_ids.add(step.step_id)
        for key in target.extensions:
            if is_reserved_extension_key(key):
                diagnostics.append(Diagnostic(code="AE008", severity=DiagnosticSeverity.WARNING, message=f"Extension key is reserved by OpenAPI Initiative: {key}", pointer=f"/{key}"))
        return diagnostics
