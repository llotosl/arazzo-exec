from __future__ import annotations

import os
import sys
from pathlib import Path

from arazzo_exec import ArazzoRunner
from arazzo_exec.core import EventBus, EventRecorder, JsonlEventLog, JsonlEventSink, RuntimeServices, StepExecutorKind, StepExecutorRegistration
from arazzo_exec.core.events import CoreEventType
from arazzo_exec.core.executors import ExtensionFieldSelector
from arazzo_exec.core.extensions import ExtensionRegistry, load_extension_reference, register_extension_references
from arazzo_exec.extensions import build_default_registry


def write_company_extension_module(tmp_path: Path) -> Path:
    module_path = tmp_path / "company_arazzo_ext.py"
    module_path.write_text(
        """
from __future__ import annotations

from dataclasses import dataclass

from arazzo_exec.core import ArazzoExtension, ExtensionRegistry, StepExecutor, StepExecutorKind, StepExecutorRegistration, StepResult
from arazzo_exec.core.executors import ExtensionFieldSelector
from arazzo_exec.core.extensions import ExtensionManifest


@dataclass(frozen=True, slots=True)
class CompanyValueExecutor(StepExecutor):
    async def execute(self, request, spec):
        value = request.evaluator().evaluate(request.step.extensions.require('x-company-value'))
        return StepResult.succeeded(request.step.step_id, outputs={'value': value})


@dataclass(frozen=True, slots=True)
class CompanyValueExtension(ArazzoExtension):
    @property
    def manifest(self):
        return ExtensionManifest(
            name='company.value',
            version='1.0.0',
            keys=('x-company-value',),
            package_extra=None,
            description='Company value extension',
        )

    def register(self, registry: ExtensionRegistry) -> None:
        registry.register_step_executor(
            StepExecutorRegistration(
                name='company.value',
                kind=StepExecutorKind.EXTENSION_OPERATION,
                selector=ExtensionFieldSelector('x-company-value'),
                executor=CompanyValueExecutor(),
            )
        )


def build_extension():
    return CompanyValueExtension()
""".lstrip(),
        encoding="utf-8",
    )
    return module_path


def company_workflow() -> dict:
    return {
        "arazzo": "1.1.0",
        "info": {"title": "Company", "version": "0.1.0"},
        "sourceDescriptions": [{"name": "api", "url": "./openapi.yaml", "type": "openapi"}],
        "workflows": [
            {
                "workflowId": "companyFlow",
                "steps": [{"stepId": "company", "x-company-value": "$inputs.value"}],
                "outputs": {"value": "$steps.company.outputs.value"},
            }
        ],
    }


def test_extension_reference_loads_class_and_runs_workflow(tmp_path: Path, monkeypatch) -> None:
    write_company_extension_module(tmp_path)
    monkeypatch.syspath_prepend(str(tmp_path))

    extensions = load_extension_reference("company_arazzo_ext:CompanyValueExtension")
    registry = ExtensionRegistry().register_extensions(extensions)

    result = ArazzoRunner.from_dict(company_workflow(), registry=registry).run(
        "companyFlow",
        inputs={"value": "from-extension"},
    )

    assert result.success
    assert result.outputs == {"value": "from-extension"}
    assert registry.knows_extension_key("x-company-value")


def test_extension_reference_loads_factory(tmp_path: Path, monkeypatch) -> None:
    write_company_extension_module(tmp_path)
    monkeypatch.syspath_prepend(str(tmp_path))

    registry = ExtensionRegistry()
    register_extension_references(registry, ["company_arazzo_ext:build_extension"])

    assert "company.value" in registry.manifests
    assert "company.value" in registry.registration_names()


def test_cli_can_list_explicit_custom_extension(tmp_path: Path) -> None:
    write_company_extension_module(tmp_path)
    env = dict(os.environ)
    existing_pythonpath = env.get("PYTHONPATH", "")
    env["PYTHONPATH"] = str(tmp_path) + (os.pathsep + existing_pythonpath if existing_pythonpath else "")

    from tests.test_cli_smoke import run_module

    previous_pythonpath = os.environ.get("PYTHONPATH")
    os.environ["PYTHONPATH"] = env["PYTHONPATH"]
    try:
        completed = run_module("arazzo_exec.cli", "extensions", "--extension", "company_arazzo_ext:CompanyValueExtension")
    finally:
        if previous_pythonpath is None:
            os.environ.pop("PYTHONPATH", None)
        else:
            os.environ["PYTHONPATH"] = previous_pythonpath

    assert completed.returncode == 0, completed.stderr
    assert "company.value" in completed.stdout
    assert "x-company-value" in completed.stdout


def test_registry_rejects_duplicate_registration_names() -> None:
    class NoopExecutor:
        async def execute(self, request, spec):
            raise AssertionError("not called")

    registry = ExtensionRegistry()
    registration = StepExecutorRegistration(
        name="duplicate.executor",
        kind=StepExecutorKind.EXTENSION_OPERATION,
        selector=ExtensionFieldSelector("x-one"),
        executor=NoopExecutor(),  # type: ignore[arg-type]
    )
    registry.register_step_executor(registration)
    try:
        registry.register_step_executor(
            StepExecutorRegistration(
                name="duplicate.executor",
                kind=StepExecutorKind.EXTENSION_OPERATION,
                selector=ExtensionFieldSelector("x-two"),
                executor=NoopExecutor(),  # type: ignore[arg-type]
            )
        )
    except ValueError as exc:
        assert "duplicate.executor" in str(exc)
    else:  # pragma: no cover - explicit failure message.
        raise AssertionError("duplicate registration name was accepted")


def test_event_reader_and_jsonl_reader(tmp_path: Path) -> None:
    jsonl_path = tmp_path / "events.jsonl"
    recorder = EventRecorder()
    services = RuntimeServices.default_local(event_bus=EventBus(sinks=(recorder, JsonlEventSink(jsonl_path))))
    workflow = {
        "arazzo": "1.1.0",
        "info": {"title": "Events", "version": "0.1.0"},
        "sourceDescriptions": [{"name": "api", "url": "./openapi.yaml", "type": "openapi"}],
        "workflows": [
            {
                "workflowId": "eventsFlow",
                "steps": [{"stepId": "job", "x-ae-job": {"command": ["python", "--version"]}}],
                "outputs": {"exitCode": "$steps.job.outputs.exitCode"},
            }
        ],
    }

    result = ArazzoRunner.from_dict(workflow, registry=build_default_registry(), services=services, event_recorder=recorder).run("eventsFlow")

    assert result.success
    reader = result.event_reader()
    assert reader.count_by_type()[CoreEventType.STEP_COMPLETED] == 1
    assert reader.by_step("job")
    assert reader.failed_steps() == ()
    assert reader.timeline()[0].type == CoreEventType.RUN_STARTED

    jsonl_reader = JsonlEventLog.read(jsonl_path)
    assert len(jsonl_reader.by_type(CoreEventType.STEP_COMPLETED)) == 1
    assert jsonl_reader.by_step("job")
    assert jsonl_reader.count_by_type()[CoreEventType.RUN_COMPLETED] == 1


def test_cli_events_command_counts_jsonl_events(tmp_path: Path) -> None:
    jsonl_path = tmp_path / "events.jsonl"
    jsonl_path.write_text(
        '\n'.join(
            [
                '{"type":"run.started","severity":"info","workflow_id":"wf","step_id":null,"error":null}',
                '{"type":"step.failed","severity":"error","workflow_id":"wf","step_id":"bad","error":{"message":"boom"}}',
                '{"type":"step.failed","severity":"error","workflow_id":"wf","step_id":"bad","error":{"message":"boom again"}}',
            ]
        )
        + '\n',
        encoding="utf-8",
    )

    from tests.test_cli_smoke import run_module

    counted = run_module("arazzo_exec.cli", "events", str(jsonl_path), "--errors", "--count-by-type")

    assert counted.returncode == 0, counted.stderr
    assert "step.failed 2" in counted.stdout

    filtered = run_module("arazzo_exec.cli", "events", str(jsonl_path), "--step", "bad", "--limit", "1")

    assert filtered.returncode == 0, filtered.stderr
    assert filtered.stdout.count("step.failed") == 1
