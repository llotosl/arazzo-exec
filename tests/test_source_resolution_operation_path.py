from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

from arazzo_exec import ArazzoRunner
from arazzo_exec.core.events import CoreEventType
from arazzo_exec.core.execution import RuntimeServices
from arazzo_exec.core.io import LoadedSourceDocument, SourceLoader
from arazzo_exec.core.io.source_resolver import resolve_json_pointer
from arazzo_exec.extensions import build_default_registry


OPENAPI_DOC = {
    "openapi": "3.1.0",
    "info": {"title": "API", "version": "0.1.0"},
    "paths": {
        "/things/{thingId}": {
            "get": {
                "operationId": "getThing",
                "responses": {"200": {"description": "ok"}},
            }
        }
    },
}


ASYNCAPI_DOC = {
    "asyncapi": "3.1.0",
    "info": {"title": "Events", "version": "0.1.0"},
    "channels": {"orders": {"address": "orders.v1"}},
    "operations": {
        "publishOrder": {"action": "send", "channel": {"$ref": "#/channels/orders"}},
        "receiveOrder": {"action": "receive", "channel": {"$ref": "#/channels/orders"}},
    },
}


@dataclass(slots=True)
class CountingSourceLoader(SourceLoader):
    documents: dict[str, dict[str, Any]]
    calls: int = 0

    async def load(self, source, *, base_path: Path | None = None) -> LoadedSourceDocument:
        self.calls += 1
        return LoadedSourceDocument(source=source, uri=f"memory://{source.name}", document=dict(self.documents[source.name]))


def test_openapi_operation_path_resolves_json_pointer_and_uses_per_run_source_cache() -> None:
    loader = CountingSourceLoader({"api": OPENAPI_DOC})
    services = RuntimeServices.default_local().with_security_policy(RuntimeServices.default_local().security_policy)
    services = RuntimeServices(source_loader=loader, event_bus=services.event_bus, security_policy=services.security_policy)
    data = {
        "arazzo": "1.1.0",
        "info": {"title": "Operation path", "version": "0.1.0"},
        "sourceDescriptions": [{"name": "api", "url": "./openapi.yaml", "type": "openapi"}],
        "workflows": [
            {
                "workflowId": "flow",
                "steps": [
                    {
                        "stepId": "first",
                        "operationPath": "$sourceDescriptions.api#/paths/~1things~1{thingId}/get",
                        "parameters": [{"name": "thingId", "in": "path", "value": "one"}],
                    },
                    {
                        "stepId": "second",
                        "operationPath": "$sourceDescriptions.api#/paths/~1things~1{thingId}/get",
                        "parameters": [{"name": "thingId", "in": "path", "value": "two"}],
                    },
                ],
                "outputs": {"firstUrl": "$steps.first.outputs.url", "secondUrl": "$steps.second.outputs.url"},
            }
        ],
    }

    result = ArazzoRunner.from_dict(data, registry=build_default_registry(), services=services).run(
        "flow",
        runtime={"baseUrl": "https://api.example.com", "security": {"dryRun": True, "allowedHosts": ["api.example.com"]}},
    )

    assert result.success
    assert result.outputs == {
        "firstUrl": "https://api.example.com/things/one",
        "secondUrl": "https://api.example.com/things/two",
    }
    assert loader.calls == 1
    assert CoreEventType.HTTP_REQUEST in [event.type for event in result.events]


def test_operation_path_without_source_uses_single_source_description() -> None:
    loader = CountingSourceLoader({"api": OPENAPI_DOC})
    services = RuntimeServices(source_loader=loader)
    data = {
        "arazzo": "1.1.0",
        "info": {"title": "Local operation path", "version": "0.1.0"},
        "sourceDescriptions": [{"name": "api", "url": "./openapi.yaml", "type": "openapi"}],
        "workflows": [
            {
                "workflowId": "flow",
                "steps": [
                    {
                        "stepId": "call",
                        "operationPath": "#/paths/~1things~1{thingId}/get",
                        "parameters": [{"name": "thingId", "in": "path", "value": "abc"}],
                    }
                ],
                "outputs": {"url": "$steps.call.outputs.url"},
            }
        ],
    }

    result = ArazzoRunner.from_dict(data, registry=build_default_registry(), services=services).run(
        "flow",
        runtime={"baseUrl": "https://api.example.com", "security": {"dryRun": True, "allowedHosts": ["api.example.com"]}},
    )

    assert result.success
    assert result.outputs == {"url": "https://api.example.com/things/abc"}


def test_asyncapi_operation_path_can_resolve_operation_pointer() -> None:
    loader = CountingSourceLoader({"events": ASYNCAPI_DOC})
    services = RuntimeServices(source_loader=loader)
    data = {
        "arazzo": "1.1.0",
        "info": {"title": "Async operation path", "version": "0.1.0"},
        "sourceDescriptions": [{"name": "events", "url": "./asyncapi.yaml", "type": "asyncapi"}],
        "workflows": [
            {
                "workflowId": "eventsFlow",
                "steps": [
                    {
                        "stepId": "send",
                        "operationPath": "$sourceDescriptions.events#/operations/publishOrder",
                        "action": "send",
                        "requestBody": {"payload": {"orderId": "ord-1"}},
                    },
                    {
                        "stepId": "receive",
                        "operationPath": "$sourceDescriptions.events#/operations/receiveOrder",
                        "action": "receive",
                        "dependsOn": ["send"],
                        "timeout": 1000,
                    },
                ],
                "outputs": {"orderId": "$steps.receive.outputs.payload.orderId", "channel": "$steps.receive.outputs.channel"},
            }
        ],
    }

    result = ArazzoRunner.from_dict(data, registry=build_default_registry(), services=services).run("eventsFlow")

    assert result.success
    assert result.outputs == {"orderId": "ord-1", "channel": "orders.v1"}
    assert loader.calls == 1


def test_json_pointer_unescapes_tokens() -> None:
    assert resolve_json_pointer({"a/b": {"~key": 42}}, "#/a~1b/~0key") == 42
