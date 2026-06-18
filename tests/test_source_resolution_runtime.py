from __future__ import annotations

from pathlib import Path

import yaml

from arazzo_exec.core import ArazzoRunner, RuntimeServices, parse_arazzo_path
from arazzo_exec.core.ast import SourceDescription
from arazzo_exec.core.io import MemorySourceLoader, LoadedSourceDocument, SourceLoader
from arazzo_exec.extensions import build_default_registry


class CountingMemorySourceLoader(SourceLoader):
    def __init__(self, documents, counter: dict[str, int]) -> None:
        self.loader = MemorySourceLoader(documents=documents)
        self.counter = counter

    async def load(self, source: SourceDescription, *, base_path: Path | None = None) -> LoadedSourceDocument:
        self.counter[source.name] = self.counter.get(source.name, 0) + 1
        return await self.loader.load(source, base_path=base_path)


def test_run_state_reuses_loaded_sources_and_supports_operation_path(tmp_path: Path) -> None:
    workflow = tmp_path / "workflow.arazzo.yaml"
    workflow.write_text(
        yaml.safe_dump(
            {
                "arazzo": "1.1.0",
                "info": {"title": "Operation path", "version": "0.1.0"},
                "sourceDescriptions": [
                    {"name": "api", "url": "./openapi.yaml", "type": "openapi"},
                ],
                "workflows": [
                    {
                        "workflowId": "happyPath",
                        "outputs": {
                            "pathUrl": "$steps.byPath.outputs.url",
                            "idUrl": "$steps.byId.outputs.url",
                        },
                        "steps": [
                            {
                                "stepId": "byPath",
                                "operationPath": "$sourceDescriptions.api#/paths/~1items/get",
                            },
                            {
                                "stepId": "byId",
                                "operationId": "$sourceDescriptions.api.listItems",
                            },
                        ],
                    }
                ],
            },
            sort_keys=False,
        ),
        encoding="utf-8",
    )
    openapi = {
        "openapi": "3.1.0",
        "info": {"title": "API", "version": "1.0.0"},
        "servers": [{"url": "https://api.example.test"}],
        "paths": {
            "/items": {
                "get": {
                    "operationId": "listItems",
                    "responses": {"200": {"description": "ok"}},
                }
            }
        },
    }
    counts: dict[str, int] = {}
    services = RuntimeServices.default_local(
        namespaces={},
    )
    services = RuntimeServices(
        source_loader=CountingMemorySourceLoader(documents={"api": openapi}, counter=counts),
        expression_engine=services.expression_engine,
        criteria_engine=services.criteria_engine,
        event_bus=services.event_bus,
        security_policy=services.security_policy,
        resource_manager=services.resource_manager,
    )

    runner = ArazzoRunner.from_path(workflow, registry=build_default_registry(), services=services)
    result = runner.run("happyPath", runtime={"security": {"dryRun": True}})

    assert result.success
    assert result.outputs == {
        "pathUrl": "https://api.example.test/items",
        "idUrl": "https://api.example.test/items",
    }
    assert counts == {"api": 1}


def test_runtime_base_urls_override_openapi_servers(tmp_path: Path) -> None:
    workflow = tmp_path / "workflow.arazzo.yaml"
    workflow.write_text(
        yaml.safe_dump(
            {
                "arazzo": "1.1.0",
                "info": {"title": "Base URL", "version": "0.1.0"},
                "sourceDescriptions": [{"name": "api", "url": "./openapi.yaml", "type": "openapi"}],
                "workflows": [
                    {
                        "workflowId": "baseUrl",
                        "outputs": {"url": "$steps.call.outputs.url"},
                        "steps": [{"stepId": "call", "operationId": "$sourceDescriptions.api.getThing"}],
                    }
                ],
            },
            sort_keys=False,
        ),
        encoding="utf-8",
    )
    openapi = {
        "openapi": "3.1.0",
        "info": {"title": "API", "version": "1.0.0"},
        "servers": [{"url": "https://server.example.test/root"}],
        "paths": {"/thing": {"get": {"operationId": "getThing", "responses": {"200": {"description": "ok"}}}}},
    }
    services = RuntimeServices.default_local()
    services = RuntimeServices(
        source_loader=MemorySourceLoader({"api": openapi}),
        expression_engine=services.expression_engine,
        criteria_engine=services.criteria_engine,
        event_bus=services.event_bus,
        security_policy=services.security_policy,
        resource_manager=services.resource_manager,
    )

    runner = ArazzoRunner.from_path(workflow, registry=build_default_registry(), services=services)
    result = runner.run(
        "baseUrl",
        runtime={
            "baseUrls": {"api": "https://runtime.example.test/v1"},
            "security": {"dryRun": True},
        },
    )

    assert result.success
    assert result.outputs["url"] == "https://runtime.example.test/v1/thing"


def test_bare_operation_path_uses_single_openapi_source_and_validates(tmp_path: Path) -> None:
    from arazzo_exec.core.validation.runner import build_validation_pipeline

    workflow = tmp_path / "workflow.arazzo.yaml"
    document_data = {
        "arazzo": "1.1.0",
        "info": {"title": "Bare pointer", "version": "0.1.0"},
        "sourceDescriptions": [{"name": "api", "url": "./openapi.yaml", "type": "openapi"}],
        "workflows": [
            {
                "workflowId": "bare",
                "outputs": {"url": "$steps.call.outputs.url"},
                "steps": [{"stepId": "call", "operationPath": "#/paths/~1thing/get"}],
            }
        ],
    }
    workflow.write_text(yaml.safe_dump(document_data, sort_keys=False), encoding="utf-8")
    openapi = {
        "openapi": "3.1.0",
        "info": {"title": "API", "version": "1.0.0"},
        "servers": [{"url": "https://api.example.test"}],
        "paths": {"/thing": {"get": {"operationId": "getThing", "responses": {"200": {"description": "ok"}}}}},
    }
    services = RuntimeServices.default_local()
    services = RuntimeServices(
        source_loader=MemorySourceLoader({"api": openapi}),
        expression_engine=services.expression_engine,
        criteria_engine=services.criteria_engine,
        event_bus=services.event_bus,
        security_policy=services.security_policy,
        resource_manager=services.resource_manager,
    )
    runner = ArazzoRunner.from_path(workflow, registry=build_default_registry(), services=services)

    validation = build_validation_pipeline(build_default_registry()).validate(parse_arazzo_path(workflow))
    result = runner.run("bare", runtime={"security": {"dryRun": True}})

    assert validation.ok
    assert result.success
    assert result.outputs["url"] == "https://api.example.test/thing"
