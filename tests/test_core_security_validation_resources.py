from __future__ import annotations

from dataclasses import dataclass, field, replace
from typing import Any

from arazzo_exec import ArazzoRunner
from arazzo_exec.core import (
    ArazzoExtension,
    CoreEventType,
    ExtensionRegistry,
    ResourceContext,
    ResourceManager,
    RuntimeResource,
    RuntimeServices,
    StepExecutor,
    StepExecutorKind,
    StepExecutorRegistration,
    StepResult,
    parse_arazzo_dict,
)
from arazzo_exec.core.executors import ExtensionFieldSelector
from arazzo_exec.core.extensions import ExtensionManifest
from arazzo_exec.core.validation import DiagnosticSeverity, EnvValidator
from arazzo_exec.core.validation.env_validator import collect_env_references
from arazzo_exec.core.validation.runner import build_validation_pipeline
from arazzo_exec.extensions import build_default_registry


@dataclass(frozen=True, slots=True)
class ValueExecutor(StepExecutor):
    async def execute(self, request, spec):
        return StepResult.succeeded(request.step.step_id, outputs={"value": request.step.extensions.require("x-company-value")})


@dataclass(frozen=True, slots=True)
class ValueExtension(ArazzoExtension):
    @property
    def manifest(self) -> ExtensionManifest:
        return ExtensionManifest(
            name="company.value.resource-test",
            version="1.0.0",
            keys=("x-company-value",),
            package_extra=None,
            description="Value test extension",
        )

    def register(self, registry: ExtensionRegistry) -> None:
        registry.register_step_executor(
            StepExecutorRegistration(
                name="company.value.resource-test",
                kind=StepExecutorKind.EXTENSION_OPERATION,
                selector=ExtensionFieldSelector("x-company-value"),
                executor=ValueExecutor(),
            )
        )


@dataclass(slots=True)
class ProbeResource(RuntimeResource):
    calls: list[str] = field(default_factory=list)

    async def start(self, context: ResourceContext) -> None:
        self.calls.append(f"start:{context.workflow_id}")

    async def stop(self, context: ResourceContext) -> None:
        self.calls.append(f"stop:{context.workflow_id}")


def test_runtime_resource_lifecycle_wraps_successful_run() -> None:
    resource = ProbeResource()
    services = replace(RuntimeServices.default_local(), resource_manager=ResourceManager((resource,)))
    registry = ExtensionRegistry().register_extension(ValueExtension())
    data = {
        "arazzo": "1.1.0",
        "info": {"title": "Resources", "version": "0.1.0"},
        "sourceDescriptions": [{"name": "api", "url": "./openapi.yaml", "type": "openapi"}],
        "workflows": [
            {
                "workflowId": "resourceFlow",
                "steps": [{"stepId": "value", "x-company-value": "ok"}],
                "outputs": {"value": "$steps.value.outputs.value"},
            }
        ],
    }

    result = ArazzoRunner.from_dict(data, registry=registry, services=services).run("resourceFlow")

    assert result.success
    assert resource.calls == ["start:resourceFlow", "stop:resourceFlow"]


def test_http_security_policy_denies_disallowed_method_before_request(tmp_path) -> None:
    openapi_path = tmp_path / "openapi.yaml"
    openapi_path.write_text(
        """
openapi: 3.1.0
info:
  title: API
  version: 0.1.0
paths:
  /danger:
    delete:
      operationId: deleteDanger
""".strip(),
        encoding="utf-8",
    )
    data = {
        "arazzo": "1.1.0",
        "info": {"title": "Security", "version": "0.1.0"},
        "sourceDescriptions": [{"name": "api", "url": str(openapi_path), "type": "openapi"}],
        "workflows": [
            {"workflowId": "securityFlow", "steps": [{"stepId": "delete", "operationId": "$sourceDescriptions.api.deleteDanger"}]}
        ],
    }

    result = ArazzoRunner.from_dict(data, registry=build_default_registry()).run(
        "securityFlow",
        runtime={"baseUrl": "https://example.com", "security": {"allowedMethods": ["GET"]}},
    )

    assert not result.success
    assert CoreEventType.SECURITY_DENIED in [event.type for event in result.events]
    assert "DELETE" in (result.error.message if result.error else "")


def test_job_security_policy_can_disable_local_commands() -> None:
    data = {
        "arazzo": "1.1.0",
        "info": {"title": "Job security", "version": "0.1.0"},
        "sourceDescriptions": [{"name": "api", "url": "./openapi.yaml", "type": "openapi"}],
        "workflows": [
            {"workflowId": "jobFlow", "steps": [{"stepId": "job", "x-ae-job": {"command": ["python", "--version"]}}]}
        ],
    }

    result = ArazzoRunner.from_dict(data, registry=build_default_registry()).run(
        "jobFlow",
        runtime={"security": {"allowJobExecution": False}},
    )

    assert not result.success
    assert CoreEventType.SECURITY_DENIED in [event.type for event in result.events]


def test_env_reference_collection_and_validator() -> None:
    data: dict[str, Any] = {
        "arazzo": "1.1.0",
        "info": {"title": "Env", "version": "0.1.0"},
        "x-ae-runtime": {"auth": {"api": {"bearerEnv": "API_TOKEN"}}},
        "sourceDescriptions": [{"name": "api", "url": "./openapi.yaml", "type": "openapi"}],
        "workflows": [
            {
                "workflowId": "envFlow",
                "steps": [
                    {
                        "stepId": "db",
                        "x-ae-db": {"dsnEnv": "DATABASE_URL", "queryOne": "select 1"},
                    }
                ],
            }
        ],
    }
    document = parse_arazzo_dict(data)

    references = collect_env_references(document)
    assert {reference.name for reference in references} == {"API_TOKEN", "DATABASE_URL"}

    diagnostics = EnvValidator({"API_TOKEN": "secret"}).validate(document)
    assert len(diagnostics) == 1
    assert diagnostics[0].message.endswith("DATABASE_URL")


def test_extension_validators_report_invalid_job_spec() -> None:
    document = parse_arazzo_dict(
        {
            "arazzo": "1.1.0",
            "info": {"title": "Invalid", "version": "0.1.0"},
            "sourceDescriptions": [{"name": "api", "url": "./openapi.yaml", "type": "openapi"}],
            "workflows": [
                {"workflowId": "invalidFlow", "steps": [{"stepId": "job", "x-ae-job": {"command": []}}]}
            ],
        }
    )

    result = build_validation_pipeline(build_default_registry()).validate(document)

    assert not result.ok
    assert any(diagnostic.code == "AE-JOB002" and diagnostic.severity == DiagnosticSeverity.ERROR for diagnostic in result.diagnostics)
