from __future__ import annotations

from abc import ABC
from dataclasses import dataclass
from pathlib import Path

import yaml

from arazzo_exec.core import (
    ArazzoExtension,
    ArazzoRunner,
    CoreEventType,
    ExtensionRegistry,
    StepExecutor,
    StepExecutorKind,
    StepExecutorRegistration,
    StepResult,
    parse_arazzo_path,
)
from arazzo_exec.core.executors import ExtensionFieldSelector
from arazzo_exec.core.executors.resolver import StepExecutorResolver
from arazzo_exec.core.extensions import ExtensionManifest
from arazzo_exec.extensions import build_default_registry


def write_job_arazzo(path: Path) -> Path:
    path.write_text(
        yaml.safe_dump(
            {
                "arazzo": "1.1.0",
                "info": {"title": "Architecture test", "version": "0.1.0"},
                "sourceDescriptions": [
                    {"name": "api", "url": "./openapi.yaml", "type": "openapi"},
                ],
                "workflows": [
                    {
                        "workflowId": "happyPath",
                        "outputs": {"exitCode": "$steps.job.outputs.exitCode"},
                        "steps": [
                            {
                                "stepId": "job",
                                "x-ae-job": {"command": ["python", "--version"]},
                                "x-ae-successCriteria": [
                                    {"context": "$job.exitCode", "condition": "$ == 0", "type": "simple"}
                                ],
                            }
                        ],
                    }
                ],
            },
            sort_keys=False,
        ),
        encoding="utf-8",
    )
    return path


def test_ast_preserves_extensions_and_typed_actions(tmp_path: Path) -> None:
    arazzo_path = write_job_arazzo(tmp_path / "workflow.arazzo.yaml")
    document = parse_arazzo_path(arazzo_path)

    workflow = document.workflow_by_id("happyPath")
    step = workflow.step_by_id("job")

    assert document.arazzo == "1.1.0"
    assert "x-ae-job" in step.extensions
    assert step.extensions.require("x-ae-job")["command"] == ["python", "--version"]
    assert step.on_success == ()


def test_default_registry_is_factory_not_global_singleton() -> None:
    first = build_default_registry()
    second = build_default_registry()

    assert first is not second
    assert first.step_executor_registrations is not second.step_executor_registrations
    assert first.knows_extension_key("x-ae-job")
    assert first.knows_extension_key("x-ae-successCriteria")


def test_step_executor_is_explicitly_resolved_from_registry(tmp_path: Path) -> None:
    document = parse_arazzo_path(write_job_arazzo(tmp_path / "workflow.arazzo.yaml"))
    registry = build_default_registry()
    step = document.workflow_by_id("happyPath").step_by_id("job")

    binding = StepExecutorResolver(tuple(registry.step_executor_registrations)).resolve(step, document)

    assert binding.registration.name == "jobs.local"
    assert binding.registration.selector.describe() == "extension:x-ae-job"


def test_runner_emits_typed_events_and_outputs(tmp_path: Path) -> None:
    arazzo_path = write_job_arazzo(tmp_path / "workflow.arazzo.yaml")
    runner = ArazzoRunner.from_path(arazzo_path, registry=build_default_registry())

    result = runner.run("happyPath")

    assert result.success
    assert result.outputs == {"exitCode": 0}
    event_types = [event.type for event in result.events]
    assert CoreEventType.RUN_STARTED in event_types
    assert CoreEventType.EXECUTOR_SELECTED in event_types
    assert CoreEventType.STEP_COMPLETED in event_types
    completed = [event for event in result.events if event.type == CoreEventType.STEP_COMPLETED][0]
    assert completed.payload.step_id == "job"
    assert completed.payload.output_keys == ("exitCode",)


def test_public_extension_contracts_are_abcs() -> None:
    assert issubclass(ArazzoExtension, ABC)
    assert issubclass(StepExecutor, ABC)


@dataclass(frozen=True, slots=True)
class CustomExecutor(StepExecutor):
    async def execute(self, request, spec):
        return StepResult.succeeded(request.step.step_id, outputs={"custom": True})


@dataclass(frozen=True, slots=True)
class CustomExtension(ArazzoExtension):
    @property
    def manifest(self) -> ExtensionManifest:
        return ExtensionManifest(
            name="company.custom",
            version="1.0.0",
            keys=("x-company-custom",),
            package_extra=None,
            description="Test custom extension",
        )

    def register(self, registry: ExtensionRegistry) -> None:
        registry.register_step_executor(
            StepExecutorRegistration(
                name="company.custom",
                kind=StepExecutorKind.EXTENSION_OPERATION,
                selector=ExtensionFieldSelector("x-company-custom"),
                executor=CustomExecutor(),
            )
        )


def test_custom_extension_can_register_explicit_executor() -> None:
    registry = ExtensionRegistry().register_extension(CustomExtension())
    data = {
        "arazzo": "1.1.0",
        "info": {"title": "Custom", "version": "0.1.0"},
        "sourceDescriptions": [{"name": "api", "url": "./openapi.yaml", "type": "openapi"}],
        "workflows": [
            {
                "workflowId": "customFlow",
                "steps": [{"stepId": "custom", "x-company-custom": {}}],
                "outputs": {"custom": "$steps.custom.outputs.custom"},
            }
        ],
    }

    result = ArazzoRunner.from_dict(data, registry=registry).run("customFlow")

    assert result.success
    assert result.outputs == {"custom": True}
