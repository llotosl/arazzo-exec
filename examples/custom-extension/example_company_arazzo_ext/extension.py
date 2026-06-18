from __future__ import annotations

from dataclasses import dataclass
from typing import Mapping

from arazzo_exec.core import (
    ArazzoExtension,
    ExtensionRegistry,
    StepExecutor,
    StepExecutorKind,
    StepExecutorRegistration,
    StepResult,
)
from arazzo_exec.core.executors import ExtensionFieldSelector
from arazzo_exec.core.extensions import ExtensionManifest


@dataclass(frozen=True, slots=True)
class CompanyCheckExecutor(StepExecutor):
    async def execute(self, request, spec: object | None) -> StepResult:
        data = spec if isinstance(spec, Mapping) else request.step.extensions.require("x-company-check")
        evaluator = request.evaluator()
        actual = evaluator.evaluate(data["actual"])
        expected = evaluator.evaluate(data["expected"])
        success = actual == expected
        outputs = {"actual": actual, "expected": expected, "success": success}
        if not success:
            return StepResult.failed(request.step.step_id, f"Expected {expected!r}, got {actual!r}")
        return StepResult.succeeded(request.step.step_id, outputs=outputs)


@dataclass(frozen=True, slots=True)
class CompanyChecksExtension(ArazzoExtension):
    @property
    def manifest(self) -> ExtensionManifest:
        return ExtensionManifest(
            name="company.checks",
            version="1.0.0",
            keys=("x-company-check",),
            package_extra=None,
            description="Example project-local x-company-* checks.",
        )

    def register(self, registry: ExtensionRegistry) -> None:
        registry.register_step_executor(
            StepExecutorRegistration(
                name="company.check",
                kind=StepExecutorKind.EXTENSION_OPERATION,
                selector=ExtensionFieldSelector("x-company-check"),
                executor=CompanyCheckExecutor(),
            )
        )
