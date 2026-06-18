from __future__ import annotations

from dataclasses import dataclass

from arazzo_exec.core import ArazzoRunner
from arazzo_exec.core.execution import ResourceContext, RuntimeResource, StepExecutionRequest, StepResult
from arazzo_exec.core.executors import ExtensionFieldSelector, StepExecutorKind, StepExecutorRegistration
from arazzo_exec.core.extensions import ArazzoExtension, ExtensionManifest, ExtensionRegistry, StepExecutor
from arazzo_exec.extensions import build_default_registry


@dataclass(slots=True)
class StaticResource(RuntimeResource):
    key: str = "company.value"
    value: str = "from-resource"
    started: bool = False
    stopped: bool = False

    @property
    def name(self) -> str:
        return "company.static"

    async def start(self, context: ResourceContext) -> None:
        self.started = True
        context.resources.set(self.key, self.value)

    async def stop(self, context: ResourceContext) -> None:
        self.stopped = True
        context.resources.remove(self.key)


@dataclass(frozen=True, slots=True)
class ResourceReadingExecutor(StepExecutor):
    key: str = "company.value"

    async def execute(self, request: StepExecutionRequest, spec: object | None) -> StepResult:
        return StepResult.succeeded(request.step.step_id, outputs={"value": request.resources.require(self.key, str)})


@dataclass(frozen=True, slots=True)
class CompanyResourceExtension(ArazzoExtension):
    resource: StaticResource

    @property
    def manifest(self) -> ExtensionManifest:
        return ExtensionManifest(
            name="company.resource",
            version="1.0.0",
            keys=("x-company-resource",),
            package_extra=None,
            description="Test extension that exposes a run-scoped resource.",
        )

    def register(self, registry: ExtensionRegistry) -> None:
        registry.register_runtime_resource(self.resource)
        registry.register_step_executor(
            StepExecutorRegistration(
                name="company.resource",
                kind=StepExecutorKind.EXTENSION_OPERATION,
                selector=ExtensionFieldSelector("x-company-resource"),
                executor=ResourceReadingExecutor(),
            )
        )


def test_extension_registered_resource_is_available_to_executor() -> None:
    resource = StaticResource()
    registry = build_default_registry()
    registry.register_extension(CompanyResourceExtension(resource))
    runner = ArazzoRunner.from_dict(
        {
            "arazzo": "1.1.0",
            "info": {"title": "Resource", "version": "1.0.0"},
            "sourceDescriptions": [],
            "workflows": [
                {
                    "workflowId": "main",
                    "steps": [{"stepId": "read", "x-company-resource": {}}],
                    "outputs": {"value": "$steps.read.outputs.value"},
                }
            ],
        },
        registry=registry,
    )

    result = runner.run("main")

    assert result.success
    assert result.outputs == {"value": "from-resource"}
    assert resource.started is True
    assert resource.stopped is True
    assert [
        str(event.type)
        for event in result.events
        if event.type.startswith("resource.") and getattr(event.payload, "resource_name", None) == "company.static"
    ] == [
        "resource.starting",
        "resource.started",
        "resource.stopping",
        "resource.stopped",
    ]


def test_db_resource_keeps_sqlite_memory_database_alive_for_run() -> None:
    runner = ArazzoRunner.from_dict(
        {
            "arazzo": "1.1.0",
            "info": {"title": "SQLite resource", "version": "1.0.0"},
            "sourceDescriptions": [],
            "x-ae-runtime": {
                "database": {
                    "connections": {
                        "billing": {
                            "dsn": "sqlite:///:memory:",
                            "init": [
                                "create table invoices (id text primary key, status text)",
                                "insert into invoices (id, status) values ('inv-1', 'CREATED')",
                            ],
                        }
                    }
                }
            },
            "workflows": [
                {
                    "workflowId": "main",
                    "steps": [
                        {
                            "stepId": "assertInvoice",
                            "x-ae-db": {
                                "connection": "billing",
                                "queryOne": "select status from invoices where id = :invoice_id",
                                "args": {"invoice_id": "$inputs.invoiceId"},
                                "expect": {"status": "CREATED"},
                            },
                        }
                    ],
                    "outputs": {"status": "$steps.assertInvoice.outputs.status"},
                }
            ],
        },
        registry=build_default_registry(),
    )

    result = runner.run("main", inputs={"invoiceId": "inv-1"})

    assert result.success
    assert result.outputs == {"status": "CREATED"}
    resource_event_types = [str(event.type) for event in result.events if event.type.startswith("resource.") and getattr(event.payload, "resource_name", None) == "db.runtime"]
    assert "resource.started" in resource_event_types
    assert "resource.stopped" in resource_event_types
