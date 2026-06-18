from __future__ import annotations

from pathlib import Path

import yaml

from arazzo_exec import ArazzoRunner
from arazzo_exec.core import parse_arazzo_dict
from arazzo_exec.core import CoreEventType
from arazzo_exec.core.validation import collect_env_references
from arazzo_exec.extensions import build_default_registry


def _write_openapi(path: Path, *, method: str = "get", operation_id: str = "getThing") -> None:
    path.write_text(
        yaml.safe_dump(
            {
                "openapi": "3.1.0",
                "info": {"title": "API", "version": "0.1.0"},
                "paths": {
                    "/things/{thingId}": {
                        method: {
                            "operationId": operation_id,
                            "parameters": [
                                {"name": "thingId", "in": "path", "required": True, "schema": {"type": "string"}},
                            ],
                            "responses": {"200": {"description": "ok"}},
                        }
                    }
                },
            },
            sort_keys=False,
        ),
        encoding="utf-8",
    )


def _write_arazzo(path: Path, *, operation_id: str = "getThing") -> None:
    path.write_text(
        yaml.safe_dump(
            {
                "arazzo": "1.1.0",
                "info": {"title": "Flow", "version": "0.1.0"},
                "sourceDescriptions": [{"name": "api", "url": "./openapi.yaml", "type": "openapi"}],
                "workflows": [
                    {
                        "workflowId": "flow",
                        "steps": [
                            {
                                "stepId": "call",
                                "operationId": f"$sourceDescriptions.api.{operation_id}",
                                "parameters": [{"name": "thingId", "in": "path", "value": "$inputs.thingId"}],
                            }
                        ],
                        "outputs": {"dryRun": "$steps.call.outputs.dryRun", "url": "$steps.call.outputs.url"},
                    }
                ],
            },
            sort_keys=False,
        ),
        encoding="utf-8",
    )


def test_http_dry_run_uses_auth_provider_and_redacts_events(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("TOKEN_ENV", "super-secret-token")
    _write_openapi(tmp_path / "openapi.yaml")
    workflow = tmp_path / "workflow.arazzo.yaml"
    _write_arazzo(workflow)

    result = ArazzoRunner.from_path(workflow, registry=build_default_registry()).run(
        "flow",
        inputs={"thingId": "abc"},
        runtime={
            "baseUrl": "https://api.example.com",
            "security": {"dryRun": True, "allowedHosts": ["api.example.com"]},
            "auth": {"api": {"bearerEnv": "TOKEN_ENV", "headers": {"X-Tenant": "tenant-a"}}},
        },
    )

    assert result.success
    assert result.outputs["dryRun"] is True
    assert result.outputs["url"] == "https://api.example.com/things/abc"
    request_event = next(event for event in result.events if event.type == CoreEventType.HTTP_REQUEST)
    assert request_event.payload.headers["Authorization"] == "****"
    assert request_event.payload.headers["X-Tenant"] == "tenant-a"


def test_http_security_policy_denies_method_before_request(tmp_path: Path) -> None:
    _write_openapi(tmp_path / "openapi.yaml", method="post", operation_id="createThing")
    workflow = tmp_path / "workflow.arazzo.yaml"
    _write_arazzo(workflow, operation_id="createThing")

    result = ArazzoRunner.from_path(workflow, registry=build_default_registry()).run(
        "flow",
        inputs={"thingId": "abc"},
        runtime={"baseUrl": "https://api.example.com", "security": {"dryRun": True, "allowedMethods": ["GET"]}},
    )

    assert not result.success
    assert result.error is not None
    assert "method" in result.error.message.lower()


def test_security_policy_can_disable_local_sources(tmp_path: Path) -> None:
    _write_openapi(tmp_path / "openapi.yaml")
    workflow = tmp_path / "workflow.arazzo.yaml"
    _write_arazzo(workflow)

    result = ArazzoRunner.from_path(workflow, registry=build_default_registry()).run(
        "flow",
        inputs={"thingId": "abc"},
        runtime={"baseUrl": "https://api.example.com", "security": {"dryRun": True, "allowFileSources": False}},
    )

    assert not result.success
    assert result.error is not None
    assert "file" in result.error.message.lower() or "source" in result.error.message.lower()


def test_security_policy_can_disable_local_jobs() -> None:
    data = {
        "arazzo": "1.1.0",
        "info": {"title": "Jobs", "version": "0.1.0"},
        "sourceDescriptions": [{"name": "api", "url": "./openapi.yaml", "type": "openapi"}],
        "workflows": [
            {
                "workflowId": "jobs",
                "steps": [{"stepId": "job", "x-ae-job": {"command": ["python", "--version"]}}],
                "outputs": {"exitCode": "$steps.job.outputs.exitCode"},
            }
        ],
    }

    result = ArazzoRunner.from_dict(data, registry=build_default_registry()).run(
        "jobs",
        runtime={"security": {"allowJobExecution": False}},
    )

    assert not result.success
    assert result.error is not None
    assert "job" in result.error.message.lower()


def test_env_references_are_collected_from_runtime_and_extensions() -> None:
    data = {
        "arazzo": "1.1.0",
        "info": {"title": "Env", "version": "0.1.0"},
        "x-ae-runtime": {"auth": {"api": {"bearerEnv": "API_TOKEN", "headerEnv": {"X-Tenant": "TENANT_ID"}}}},
        "sourceDescriptions": [{"name": "api", "url": "./openapi.yaml", "type": "openapi"}],
        "workflows": [
            {
                "workflowId": "env",
                "steps": [{"stepId": "db", "x-ae-db": {"dsnEnv": "DATABASE_URL", "queryOne": "select 1"}}],
            }
        ],
    }

    document = parse_arazzo_dict(data)
    names = {reference.name for reference in collect_env_references(document)}

    assert {"API_TOKEN", "TENANT_ID", "DATABASE_URL"} <= names


def test_job_dry_run_uses_security_policy_without_spawning_process() -> None:
    data = {
        "arazzo": "1.1.0",
        "info": {"title": "Job dry run", "version": "0.1.0"},
        "sourceDescriptions": [{"name": "api", "url": "./openapi.yaml", "type": "openapi"}],
        "workflows": [
            {
                "workflowId": "jobDryRun",
                "steps": [{"stepId": "job", "x-ae-job": {"command": ["definitely-not-a-real-command-12345"]}}],
                "outputs": {"dryRun": "$steps.job.outputs.dryRun", "exitCode": "$steps.job.outputs.exitCode"},
            }
        ],
    }

    result = ArazzoRunner.from_dict(data, registry=build_default_registry()).run(
        "jobDryRun",
        runtime={"security": {"dryRun": True}},
    )

    assert result.success
    assert result.outputs == {"dryRun": True, "exitCode": 0}
    assert CoreEventType.SECURITY_DRY_RUN in [event.type for event in result.events]


def test_db_assertion_extension_can_assert_after_custom_step(tmp_path: Path) -> None:
    import sqlite3
    from dataclasses import dataclass

    from arazzo_exec.core import ArazzoExtension, ExtensionRegistry, StepExecutor, StepExecutorKind, StepExecutorRegistration, StepResult
    from arazzo_exec.core.executors import ExtensionFieldSelector
    from arazzo_exec.core.extensions import ExtensionManifest
    from arazzo_exec.extensions.db import DbEventType

    database_path = tmp_path / "billing.sqlite"
    with sqlite3.connect(database_path) as conn:
        conn.execute("create table invoices (id text primary key, status text)")
        conn.execute("insert into invoices (id, status) values (?, ?)", ("inv-1", "CREATED"))

    @dataclass(frozen=True, slots=True)
    class NoopExecutor(StepExecutor):
        async def execute(self, request, spec):
            return StepResult.succeeded(request.step.step_id, outputs={"ok": True})

    @dataclass(frozen=True, slots=True)
    class NoopExtension(ArazzoExtension):
        @property
        def manifest(self) -> ExtensionManifest:
            return ExtensionManifest(name="company.noop", version="1.0.0", keys=("x-company-noop",), package_extra=None, description="Noop")

        def register(self, registry: ExtensionRegistry) -> None:
            registry.register_step_executor(
                StepExecutorRegistration(
                    name="company.noop",
                    kind=StepExecutorKind.EXTENSION_OPERATION,
                    selector=ExtensionFieldSelector("x-company-noop"),
                    executor=NoopExecutor(),
                )
            )

    registry = build_default_registry().register_extension(NoopExtension())
    data = {
        "arazzo": "1.1.0",
        "info": {"title": "DB assertion", "version": "0.1.0"},
        "sourceDescriptions": [{"name": "api", "url": "./openapi.yaml", "type": "openapi"}],
        "workflows": [
            {
                "workflowId": "flow",
                "steps": [
                    {
                        "stepId": "noop",
                        "x-company-noop": {},
                        "x-ae-db-assert": {
                            "name": "invoice-created",
                            "dsn": f"sqlite:///{database_path}",
                            "queryOne": "select status from invoices where id = :invoice_id",
                            "args": {"invoice_id": "$inputs.invoiceId"},
                            "expect": {"status": "CREATED"},
                        },
                    }
                ],
                "outputs": {"ok": "$steps.noop.outputs.ok"},
            }
        ],
    }

    result = ArazzoRunner.from_dict(data, registry=registry).run("flow", inputs={"invoiceId": "inv-1"})

    assert result.success
    assert result.outputs == {"ok": True}
    assert DbEventType.DB_ASSERTION_PASSED in [event.type for event in result.events]
