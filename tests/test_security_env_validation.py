from __future__ import annotations

import os
from pathlib import Path

import yaml

from arazzo_exec import ArazzoRunner
from arazzo_exec.core import CoreEventType, parse_arazzo_dict
from arazzo_exec.core.validation.env_validator import EnvValidator, collect_env_references
from arazzo_exec.core.validation.runner import build_validation_pipeline
from arazzo_exec.extensions import build_default_registry


def write_openapi_http_workflow(tmp_path: Path, *, method: str = "post") -> Path:
    openapi_path = tmp_path / "openapi.yaml"
    openapi_path.write_text(
        yaml.safe_dump(
            {
                "openapi": "3.1.0",
                "info": {"title": "API", "version": "0.1.0"},
                "paths": {
                    "/invoices": {
                        method: {
                            "operationId": "createInvoice",
                            "responses": {"200": {"description": "ok"}},
                        }
                    }
                },
            },
            sort_keys=False,
        ),
        encoding="utf-8",
    )
    arazzo_path = tmp_path / "workflow.arazzo.yaml"
    arazzo_path.write_text(
        yaml.safe_dump(
            {
                "arazzo": "1.1.0",
                "info": {"title": "HTTP", "version": "0.1.0"},
                "sourceDescriptions": [{"name": "api", "url": "./openapi.yaml", "type": "openapi"}],
                "workflows": [
                    {
                        "workflowId": "httpFlow",
                        "steps": [
                            {
                                "stepId": "createInvoice",
                                "operationId": "$sourceDescriptions.api.createInvoice",
                                "requestBody": {"payload": {"invoiceId": "$inputs.invoiceId"}},
                            }
                        ],
                        "outputs": {"dryRun": "$steps.createInvoice.outputs.dryRun", "method": "$steps.createInvoice.outputs.method"},
                    }
                ],
            },
            sort_keys=False,
        ),
        encoding="utf-8",
    )
    return arazzo_path


def test_http_dry_run_uses_security_policy_and_redacts_events(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("API_TOKEN", "secret-token")
    arazzo_path = write_openapi_http_workflow(tmp_path, method="post")

    result = ArazzoRunner.from_path(arazzo_path, registry=build_default_registry()).run(
        "httpFlow",
        inputs={"invoiceId": "inv-1"},
        runtime={
            "baseUrl": "https://api.example.com",
            "security": {"dryRun": True, "allowedHosts": ["api.example.com"]},
            "auth": {"api": {"bearerEnv": "API_TOKEN"}},
        },
    )

    assert result.success
    assert result.outputs == {"dryRun": True, "method": "POST"}
    event_types = [event.type for event in result.events]
    assert CoreEventType.SECURITY_DRY_RUN in event_types
    request_event = next(event for event in result.events if event.type == CoreEventType.HTTP_REQUEST)
    assert request_event.payload.headers["Authorization"] == "****"


def test_http_security_policy_denies_disallowed_method(tmp_path: Path) -> None:
    arazzo_path = write_openapi_http_workflow(tmp_path, method="post")

    result = ArazzoRunner.from_path(arazzo_path, registry=build_default_registry()).run(
        "httpFlow",
        inputs={"invoiceId": "inv-1"},
        runtime={"baseUrl": "https://api.example.com", "security": {"dryRun": True, "allowedMethods": ["GET"]}},
    )

    assert not result.success
    assert result.error is not None
    assert "method POST" in result.error.message
    assert CoreEventType.SECURITY_DENIED in [event.type for event in result.events]


def test_source_loader_obeys_file_source_policy(tmp_path: Path) -> None:
    arazzo_path = write_openapi_http_workflow(tmp_path, method="get")

    result = ArazzoRunner.from_path(arazzo_path, registry=build_default_registry()).run(
        "httpFlow",
        inputs={"invoiceId": "inv-1"},
        runtime={"baseUrl": "https://api.example.com", "security": {"dryRun": True, "allowFileSources": False}},
    )

    assert not result.success
    assert result.error is not None
    assert "source" in result.error.message and "denied" in result.error.message


def test_env_validator_collects_nested_env_references(monkeypatch) -> None:
    document = parse_arazzo_dict(
        {
            "arazzo": "1.1.0",
            "info": {"title": "Env", "version": "0.1.0"},
            "sourceDescriptions": [{"name": "api", "url": "./openapi.yaml", "type": "openapi"}],
            "x-ae-runtime": {
                "auth": {"api": {"bearerEnv": "API_TOKEN", "headersEnv": {"X-Tenant": "TENANT_ENV"}}}
            },
            "workflows": [
                {
                    "workflowId": "envFlow",
                    "steps": [{"stepId": "db", "x-ae-db": {"dsnEnv": "DATABASE_URL", "queryOne": "select 1"}}],
                }
            ],
        }
    )

    references = {reference.name for reference in collect_env_references(document)}
    assert references == {"API_TOKEN", "TENANT_ENV", "DATABASE_URL"}
    monkeypatch.setenv("API_TOKEN", "token")
    diagnostics = EnvValidator(os.environ).validate(document)
    messages = [diagnostic.message for diagnostic in diagnostics]
    assert any("TENANT_ENV" in message for message in messages)
    assert any("DATABASE_URL" in message for message in messages)
    assert not any("API_TOKEN" in message for message in messages)


def test_executable_profile_validation_reports_dependency_cycle() -> None:
    document = parse_arazzo_dict(
        {
            "arazzo": "1.1.0",
            "info": {"title": "Cycle", "version": "0.1.0"},
            "sourceDescriptions": [{"name": "api", "url": "./openapi.yaml", "type": "openapi"}],
            "workflows": [
                {
                    "workflowId": "cycleFlow",
                    "steps": [
                        {"stepId": "first", "dependsOn": ["second"], "x-ae-job": {"command": ["python", "--version"]}},
                        {"stepId": "second", "dependsOn": ["first"], "x-ae-job": {"command": ["python", "--version"]}},
                    ],
                }
            ],
        }
    )

    result = build_validation_pipeline(build_default_registry()).validate(document)

    assert not result.ok
    assert "AE021" in {diagnostic.code for diagnostic in result.diagnostics}


def test_runtime_redact_headers_updates_event_processor(tmp_path: Path) -> None:
    arazzo_path = write_openapi_http_workflow(tmp_path, method="get")

    result = ArazzoRunner.from_path(arazzo_path, registry=build_default_registry()).run(
        "httpFlow",
        inputs={"invoiceId": "inv-1"},
        runtime={
            "baseUrl": "https://api.example.com",
            "security": {"dryRun": True, "redactHeaders": ["x-custom-secret"]},
            "auth": {"api": {"headers": {"X-Custom-Secret": "literal-secret"}}},
        },
    )

    assert result.success
    request_event = next(event for event in result.events if event.type == CoreEventType.HTTP_REQUEST)
    assert request_event.payload.headers["X-Custom-Secret"] == "****"
