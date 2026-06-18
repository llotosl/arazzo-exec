from __future__ import annotations

from dataclasses import dataclass

import yaml

from arazzo_exec import ArazzoRunner
from arazzo_exec.core import (
    ArazzoExtension,
    CoreEventType,
    ExtensionManifest,
    ExtensionRegistry,
    ResourceContext,
    RuntimeResource,
    StepExecutor,
    StepExecutorKind,
    StepExecutorRegistration,
    StepResult,
)
from arazzo_exec.core.events import EventReader, EventRecorder, JsonlEventLog, JsonlEventSink
from arazzo_exec.core.executors import ExtensionFieldSelector
from arazzo_exec.core.extensions import load_extension_reference, register_extension_references
from arazzo_exec.extensions import build_default_registry


@dataclass(slots=True)
class ResourceProbe(RuntimeResource):
    started: bool = False
    stopped: bool = False

    @property
    def name(self) -> str:
        return "resource.probe"

    async def start(self, context: ResourceContext) -> None:
        self.started = True
        context.resources.set("probe.value", "ready")

    async def stop(self, context: ResourceContext) -> None:
        self.stopped = True
        context.resources.remove("probe.value")


@dataclass(frozen=True, slots=True)
class ProbeExecutor(StepExecutor):
    async def execute(self, request, spec):
        return StepResult.succeeded(request.step.step_id, outputs={"value": request.resources.require("probe.value", str)})


@dataclass(slots=True)
class ProbeExtension(ArazzoExtension):
    resource: ResourceProbe

    @property
    def manifest(self) -> ExtensionManifest:
        return ExtensionManifest(
            name="company.probe-resource",
            version="1.0.0",
            keys=("x-company-probe",),
            package_extra=None,
            description="Test extension exposing a runtime resource.",
        )

    def register(self, registry: ExtensionRegistry) -> None:
        registry.register_runtime_resource(self.resource)
        registry.register_step_executor(
            StepExecutorRegistration(
                name="company.probe-resource",
                kind=StepExecutorKind.EXTENSION_OPERATION,
                selector=ExtensionFieldSelector("x-company-probe"),
                executor=ProbeExecutor(),
            )
        )


def _resource_workflow():
    return {
        "arazzo": "1.1.0",
        "info": {"title": "Resources", "version": "0.1.0"},
        "sourceDescriptions": [{"name": "api", "url": "./openapi.yaml", "type": "openapi"}],
        "workflows": [
            {
                "workflowId": "resourceFlow",
                "steps": [{"stepId": "probe", "x-company-probe": {}}],
                "outputs": {"value": "$steps.probe.outputs.value"},
            }
        ],
    }


def test_runtime_resource_store_is_available_to_extension_steps_and_emits_events() -> None:
    resource = ResourceProbe()
    registry = ExtensionRegistry().register_extension(ProbeExtension(resource))
    recorder = EventRecorder()

    result = ArazzoRunner.from_dict(_resource_workflow(), registry=registry, event_recorder=recorder).run("resourceFlow")

    assert result.success
    assert result.outputs == {"value": "ready"}
    assert resource.started
    assert resource.stopped
    reader = recorder.reader()
    assert len(reader.by_type(CoreEventType.RESOURCE_STARTED)) == 1
    assert len(reader.by_type(CoreEventType.RESOURCE_STOPPED)) == 1
    assert reader.count_by_type()[CoreEventType.STEP_COMPLETED] == 1


def test_db_extension_uses_run_scoped_sqlite_resource_for_memory_databases() -> None:
    data = {
        "arazzo": "1.1.0",
        "info": {"title": "DB Resource", "version": "0.1.0"},
        "sourceDescriptions": [{"name": "api", "url": "./openapi.yaml", "type": "openapi"}],
        "workflows": [
            {
                "workflowId": "dbFlow",
                "steps": [
                    {"stepId": "create", "x-ae-db": {"connection": "billing", "execute": "create table invoices (id text primary key, status text)"}},
                    {"stepId": "insert", "x-ae-db": {"connection": "billing", "execute": "insert into invoices(id, status) values (:id, :status)", "args": {"id": "$inputs.invoiceId", "status": "CREATED"}}},
                    {"stepId": "read", "x-ae-db": {"connection": "billing", "queryOne": "select status from invoices where id = :id", "args": {"id": "$inputs.invoiceId"}, "expect": {"status": "CREATED"}}},
                ],
                "outputs": {"status": "$steps.read.outputs.status"},
            }
        ],
    }

    result = ArazzoRunner.from_dict(data, registry=build_default_registry()).run(
        "dbFlow",
        inputs={"invoiceId": "inv-1"},
        runtime={"database": {"connections": {"billing": {"dsn": "sqlite:///:memory:"}}}},
    )

    assert result.success
    assert result.outputs == {"status": "CREATED"}
    assert CoreEventType.RESOURCE_STARTED in [event.type for event in result.events]


def test_jsonl_event_log_can_be_read_back(tmp_path) -> None:
    path = tmp_path / "events.jsonl"
    recorder = EventRecorder()
    services_events = [recorder, JsonlEventSink(path)]
    from arazzo_exec.core import EventBus, RuntimeServices

    runner = ArazzoRunner.from_dict(
        {
            "arazzo": "1.1.0",
            "info": {"title": "Events", "version": "0.1.0"},
            "sourceDescriptions": [{"name": "api", "url": "./openapi.yaml", "type": "openapi"}],
            "workflows": [{"workflowId": "eventFlow", "steps": [{"stepId": "job", "x-ae-job": {"command": ["python", "--version"]}}]}],
        },
        registry=build_default_registry(),
        services=RuntimeServices.default_local(event_bus=EventBus(sinks=tuple(services_events))),
        event_recorder=recorder,
    )

    result = runner.run("eventFlow")
    log = JsonlEventLog.read(path)

    assert result.success
    assert len(log.by_type(CoreEventType.RUN_STARTED)) == 1
    assert log.count_by_type()[CoreEventType.STEP_COMPLETED] == 1


def test_extension_reference_loader_accepts_factory_and_registers_it(tmp_path, monkeypatch) -> None:
    module_path = tmp_path / "company_ext.py"
    module_path.write_text(
        """
from dataclasses import dataclass
from arazzo_exec.core import ArazzoExtension, ExtensionManifest

@dataclass(frozen=True, slots=True)
class CompanyLoadedExtension(ArazzoExtension):
    @property
    def manifest(self):
        return ExtensionManifest(name='company.loaded', version='1.0.0', keys=('x-company-loaded',), package_extra=None, description='Loaded')
    def register(self, registry):
        registry.register_known_extension_key('x-company-loaded')

def build_extension():
    return CompanyLoadedExtension()
""".strip(),
        encoding="utf-8",
    )
    monkeypatch.syspath_prepend(str(tmp_path))

    loaded = load_extension_reference("company_ext:build_extension")
    registry = ExtensionRegistry()
    register_extension_references(registry, ["company_ext:build_extension"])

    assert len(loaded) == 1
    assert registry.knows_extension_key("x-company-loaded")
    assert "company.loaded" in registry.manifests


def test_cli_extensions_command_lists_default_extension_points() -> None:
    from tests.test_cli_smoke import run_module

    completed = run_module("arazzo_exec.cli", "extensions")

    assert completed.returncode == 0, completed.stderr
    assert "arazzo_exec.db" in completed.stdout
    assert "jobs.local" in completed.stdout
