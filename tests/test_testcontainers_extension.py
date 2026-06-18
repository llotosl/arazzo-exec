from __future__ import annotations

import sys
import types
from dataclasses import dataclass

from arazzo_exec import ArazzoRunner
from arazzo_exec.core import (
    ArazzoExtension,
    CoreEventType,
    ExtensionManifest,
    ExtensionRegistry,
    StepExecutor,
    StepExecutorKind,
    StepExecutorRegistration,
    StepResult,
)
from arazzo_exec.core.executors import ExtensionFieldSelector
from arazzo_exec.extensions import build_default_registry


class FakePostgresContainer:
    instances: list["FakePostgresContainer"] = []

    def __init__(self, image: str) -> None:
        self.image = image
        self.database = None
        self.username = None
        self.password = None
        self.started = False
        self.stopped = False
        FakePostgresContainer.instances.append(self)

    def with_database(self, value: str):
        self.database = value
        return self

    def with_username(self, value: str):
        self.username = value
        return self

    def with_password(self, value: str):
        self.password = value
        return self

    def start(self):
        self.started = True
        return self

    def stop(self):
        self.stopped = True

    def get_connection_url(self):
        return "postgresql+psycopg2://user:pass@127.0.0.1:5432/app"


class FakeRedpandaContainer:
    instances: list["FakeRedpandaContainer"] = []

    def __init__(self, image: str) -> None:
        self.image = image
        self.started = False
        self.stopped = False
        FakeRedpandaContainer.instances.append(self)

    def start(self):
        self.started = True
        return self

    def stop(self):
        self.stopped = True

    def get_bootstrap_server(self):
        return "127.0.0.1:19092"


@dataclass(frozen=True, slots=True)
class ResourceProbeExecutor(StepExecutor):
    async def execute(self, request, spec):
        keys = request.step.extensions.require("x-company-resource-probe")
        outputs = {str(key).split(".")[-1]: request.resources.require(str(key)) for key in keys}
        return StepResult.succeeded(request.step.step_id, outputs=outputs)


@dataclass(frozen=True, slots=True)
class ResourceProbeExtension(ArazzoExtension):
    @property
    def manifest(self) -> ExtensionManifest:
        return ExtensionManifest(
            name="company.resource-probe",
            version="1.0.0",
            keys=("x-company-resource-probe",),
            package_extra=None,
            description="Reads resource store keys for tests.",
        )

    def register(self, registry: ExtensionRegistry) -> None:
        registry.register_step_executor(
            StepExecutorRegistration(
                name="company.resource-probe",
                kind=StepExecutorKind.EXTENSION_OPERATION,
                selector=ExtensionFieldSelector("x-company-resource-probe"),
                executor=ResourceProbeExecutor(),
            )
        )


def install_fake_testcontainers(monkeypatch) -> None:
    package = types.ModuleType("testcontainers")
    postgres = types.ModuleType("testcontainers.postgres")
    postgres.PostgresContainer = FakePostgresContainer
    redpanda = types.ModuleType("testcontainers.redpanda")
    redpanda.RedpandaContainer = FakeRedpandaContainer
    monkeypatch.setitem(sys.modules, "testcontainers", package)
    monkeypatch.setitem(sys.modules, "testcontainers.postgres", postgres)
    monkeypatch.setitem(sys.modules, "testcontainers.redpanda", redpanda)


def test_testcontainers_resource_exposes_postgres_dsn_and_stops_container(monkeypatch) -> None:
    FakePostgresContainer.instances.clear()
    install_fake_testcontainers(monkeypatch)
    registry = build_default_registry().register_extension(ResourceProbeExtension())
    workflow = {
        "arazzo": "1.1.0",
        "info": {"title": "Containers", "version": "0.1.0"},
        "sourceDescriptions": [{"name": "api", "url": "./openapi.yaml", "type": "openapi"}],
        "workflows": [
            {
                "workflowId": "containers",
                "steps": [{"stepId": "probe", "x-company-resource-probe": ["db.dsn.billing"]}],
                "outputs": {"dsn": "$steps.probe.outputs.billing"},
            }
        ],
    }

    result = ArazzoRunner.from_dict(workflow, registry=registry).run(
        "containers",
        runtime={"testcontainers": {"postgres": {"billing": {"image": "postgres:16-alpine", "database": "app"}}}},
    )

    assert result.success
    assert result.outputs == {"dsn": "postgresql://user:pass@127.0.0.1:5432/app"}
    assert FakePostgresContainer.instances[0].image == "postgres:16-alpine"
    assert FakePostgresContainer.instances[0].database == "app"
    assert FakePostgresContainer.instances[0].started is True
    assert FakePostgresContainer.instances[0].stopped is True
    assert CoreEventType.RESOURCE_STARTED in [event.type for event in result.events]
    assert CoreEventType.RESOURCE_STOPPED in [event.type for event in result.events]


def test_testcontainers_resource_exposes_redpanda_bootstrap_servers(monkeypatch) -> None:
    FakeRedpandaContainer.instances.clear()
    install_fake_testcontainers(monkeypatch)
    registry = build_default_registry().register_extension(ResourceProbeExtension())
    workflow = {
        "arazzo": "1.1.0",
        "info": {"title": "Redpanda", "version": "0.1.0"},
        "sourceDescriptions": [{"name": "api", "url": "./openapi.yaml", "type": "openapi"}],
        "workflows": [
            {
                "workflowId": "containers",
                "steps": [{"stepId": "probe", "x-company-resource-probe": ["kafka.bootstrapServers.default"]}],
                "outputs": {"bootstrap": "$steps.probe.outputs.default"},
            }
        ],
    }

    result = ArazzoRunner.from_dict(workflow, registry=registry).run(
        "containers",
        runtime={"testcontainers": {"redpanda": {"default": {"image": "redpanda:test"}}}},
    )

    assert result.success
    assert result.outputs == {"bootstrap": "127.0.0.1:19092"}
    assert FakeRedpandaContainer.instances[0].image == "redpanda:test"
    assert FakeRedpandaContainer.instances[0].stopped is True
