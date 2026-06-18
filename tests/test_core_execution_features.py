from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import yaml

from arazzo_exec import ArazzoRunner
from arazzo_exec.core import (
    ArazzoExtension,
    CoreEventType,
    ExtensionRegistry,
    StepExecutor,
    StepExecutorKind,
    StepExecutorRegistration,
    StepResult,
)
from arazzo_exec.core.events import ErrorInfo
from arazzo_exec.core.executors import ExtensionFieldSelector
from arazzo_exec.core.extensions import ExtensionManifest
from arazzo_exec.extensions import build_default_registry
from arazzo_exec.extensions.asyncapi import AsyncApiEventType


@dataclass(slots=True)
class FlakyExecutor(StepExecutor):
    calls: int = 0

    async def execute(self, request, spec):
        self.calls += 1
        if self.calls == 1:
            return StepResult.failed(request.step.step_id, ErrorInfo(type="Flaky", message="first failure"))
        return StepResult.succeeded(request.step.step_id, outputs={"attempt": self.calls})


@dataclass(slots=True)
class FlakyExtension(ArazzoExtension):
    executor: FlakyExecutor = field(default_factory=FlakyExecutor)

    @property
    def manifest(self) -> ExtensionManifest:
        return ExtensionManifest(
            name="company.flaky",
            version="1.0.0",
            keys=("x-company-flaky",),
            package_extra=None,
            description="Flaky test executor",
        )

    def register(self, registry: ExtensionRegistry) -> None:
        registry.register_step_executor(
            StepExecutorRegistration(
                name="company.flaky",
                kind=StepExecutorKind.EXTENSION_OPERATION,
                selector=ExtensionFieldSelector("x-company-flaky"),
                executor=self.executor,
            )
        )


@dataclass(frozen=True, slots=True)
class ValueExecutor(StepExecutor):
    async def execute(self, request, spec):
        value = request.step.extensions.require("x-company-value")
        return StepResult.succeeded(request.step.step_id, outputs={"value": value})


@dataclass(frozen=True, slots=True)
class ValueExtension(ArazzoExtension):
    @property
    def manifest(self) -> ExtensionManifest:
        return ExtensionManifest(
            name="company.value",
            version="1.0.0",
            keys=("x-company-value",),
            package_extra=None,
            description="Value test executor",
        )

    def register(self, registry: ExtensionRegistry) -> None:
        registry.register_step_executor(
            StepExecutorRegistration(
                name="company.value",
                kind=StepExecutorKind.EXTENSION_OPERATION,
                selector=ExtensionFieldSelector("x-company-value"),
                executor=ValueExecutor(),
            )
        )


@dataclass(frozen=True, slots=True)
class EchoExecutor(StepExecutor):
    async def execute(self, request, spec):
        value = request.evaluator().evaluate(request.step.extensions.require("x-company-echo")["value"])
        return StepResult.succeeded(request.step.step_id, outputs={"value": value}, namespaces={"echo": {"value": value}})


@dataclass(frozen=True, slots=True)
class EchoExtension(ArazzoExtension):
    @property
    def manifest(self) -> ExtensionManifest:
        return ExtensionManifest(
            name="company.echo",
            version="1.0.0",
            keys=("x-company-echo",),
            package_extra=None,
            description="Echo test executor",
        )

    def register(self, registry: ExtensionRegistry) -> None:
        registry.register_step_executor(
            StepExecutorRegistration(
                name="company.echo",
                kind=StepExecutorKind.EXTENSION_OPERATION,
                selector=ExtensionFieldSelector("x-company-echo"),
                executor=EchoExecutor(),
            )
        )


def test_on_failure_retry_action_reexecutes_step() -> None:
    extension = FlakyExtension()
    registry = ExtensionRegistry().register_extension(extension)
    data = {
        "arazzo": "1.1.0",
        "info": {"title": "Retry", "version": "0.1.0"},
        "sourceDescriptions": [{"name": "api", "url": "./openapi.yaml", "type": "openapi"}],
        "workflows": [
            {
                "workflowId": "retryFlow",
                "steps": [
                    {
                        "stepId": "flaky",
                        "x-company-flaky": {},
                        "onFailure": [{"name": "tryAgain", "type": "retry", "retryLimit": 1}],
                    }
                ],
                "outputs": {"attempt": "$steps.flaky.outputs.attempt"},
            }
        ],
    }

    result = ArazzoRunner.from_dict(data, registry=registry).run("retryFlow")

    assert result.success
    assert result.outputs == {"attempt": 2}
    assert extension.executor.calls == 2
    assert CoreEventType.ACTION_RETRY in [event.type for event in result.events]


def test_nested_workflow_executor_returns_child_outputs() -> None:
    registry = build_default_registry().register_extension(ValueExtension())
    data = {
        "arazzo": "1.1.0",
        "info": {"title": "Nested", "version": "0.1.0"},
        "sourceDescriptions": [{"name": "api", "url": "./openapi.yaml", "type": "openapi"}],
        "workflows": [
            {
                "workflowId": "parent",
                "steps": [{"stepId": "callChild", "workflowId": "child"}],
                "outputs": {"answer": "$steps.callChild.outputs.answer"},
            },
            {
                "workflowId": "child",
                "steps": [{"stepId": "value", "x-company-value": 42}],
                "outputs": {"answer": "$steps.value.outputs.value"},
            },
        ],
    }

    result = ArazzoRunner.from_dict(data, registry=registry).run("parent")

    assert result.success
    assert result.outputs == {"answer": 42}


def test_in_memory_asyncapi_send_receive(tmp_path: Path) -> None:
    asyncapi_path = tmp_path / "asyncapi.yaml"
    asyncapi_path.write_text(
        yaml.safe_dump(
            {
                "asyncapi": "3.1.0",
                "info": {"title": "Events", "version": "0.1.0"},
                "channels": {"orders": {"address": "orders"}},
                "operations": {
                    "publishOrder": {"action": "send", "channel": {"$ref": "#/channels/orders"}},
                    "receiveOrder": {"action": "receive", "channel": {"$ref": "#/channels/orders"}},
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
                "info": {"title": "AsyncAPI", "version": "0.1.0"},
                "sourceDescriptions": [{"name": "events", "url": "./asyncapi.yaml", "type": "asyncapi"}],
                "workflows": [
                    {
                        "workflowId": "eventsFlow",
                        "steps": [
                            {
                                "stepId": "send",
                                "operationId": "$sourceDescriptions.events.publishOrder",
                                "action": "send",
                                "requestBody": {"payload": {"orderId": "$inputs.orderId"}},
                            },
                            {
                                "stepId": "receive",
                                "operationId": "$sourceDescriptions.events.receiveOrder",
                                "action": "receive",
                                "dependsOn": ["send"],
                                "timeout": 1000,
                            },
                        ],
                        "outputs": {"orderId": "$steps.receive.outputs.payload.orderId"},
                    }
                ],
            },
            sort_keys=False,
        ),
        encoding="utf-8",
    )

    result = ArazzoRunner.from_path(arazzo_path, registry=build_default_registry()).run("eventsFlow", inputs={"orderId": "ord-1"})

    assert result.success
    assert result.outputs == {"orderId": "ord-1"}
    assert AsyncApiEventType.MESSAGE_SENT in [event.type for event in result.events]
    assert AsyncApiEventType.MESSAGE_RECEIVED in [event.type for event in result.events]


def test_parallel_dag_updates_run_state_for_dependent_expressions() -> None:
    registry = ExtensionRegistry().register_extension(EchoExtension())
    data = {
        "arazzo": "1.1.0",
        "info": {"title": "Parallel", "version": "0.1.0"},
        "sourceDescriptions": [{"name": "api", "url": "./openapi.yaml", "type": "openapi"}],
        "workflows": [
            {
                "workflowId": "parallelFlow",
                "steps": [
                    {"stepId": "first", "x-company-echo": {"value": "alpha"}},
                    {"stepId": "second", "x-company-echo": {"value": "$steps.first.outputs.value"}},
                ],
                "outputs": {"value": "$steps.second.outputs.value"},
            }
        ],
    }

    result = ArazzoRunner.from_dict(data, registry=registry).run("parallelFlow", parallel=True)

    assert result.success
    assert result.outputs == {"value": "alpha"}


def test_on_success_goto_skips_intermediate_step() -> None:
    registry = ExtensionRegistry().register_extension(EchoExtension())
    data = {
        "arazzo": "1.1.0",
        "info": {"title": "Goto", "version": "0.1.0"},
        "sourceDescriptions": [{"name": "api", "url": "./openapi.yaml", "type": "openapi"}],
        "workflows": [
            {
                "workflowId": "gotoFlow",
                "steps": [
                    {"stepId": "first", "x-company-echo": {"value": "first"}, "onSuccess": [{"name": "jump", "type": "goto", "stepId": "third"}]},
                    {"stepId": "second", "x-company-echo": {"value": "second"}},
                    {"stepId": "third", "x-company-echo": {"value": "third"}},
                ],
                "outputs": {"value": "$steps.third.outputs.value"},
            }
        ],
    }

    result = ArazzoRunner.from_dict(data, registry=registry).run("gotoFlow")

    assert result.success
    assert result.outputs == {"value": "third"}
    assert "second" not in result.steps
    assert CoreEventType.ACTION_GOTO in [event.type for event in result.events]


def test_runtime_outputs_are_extension_output_mapper_not_runner_special_case() -> None:
    registry = build_default_registry().register_extension(EchoExtension())
    data = {
        "arazzo": "1.1.0",
        "info": {"title": "Runtime outputs", "version": "0.1.0"},
        "sourceDescriptions": [{"name": "api", "url": "./openapi.yaml", "type": "openapi"}],
        "workflows": [
            {
                "workflowId": "outputsFlow",
                "steps": [
                    {
                        "stepId": "echo",
                        "x-company-echo": {"value": "$inputs.value"},
                        "x-ae-outputs": {"copied": "$inputs.value", "fromNamespace": "$echo.value"},
                    }
                ],
                "outputs": {"copied": "$steps.echo.outputs.copied", "fromNamespace": "$steps.echo.outputs.fromNamespace"},
            }
        ],
    }

    result = ArazzoRunner.from_dict(data, registry=registry).run("outputsFlow", inputs={"value": "abc"})

    assert result.success
    assert result.outputs == {"copied": "abc", "fromNamespace": "abc"}
    assert "fromNamespace" in result.steps["echo"].outputs


def test_runtime_assertion_extension_can_use_current_result_namespaces() -> None:
    registry = build_default_registry().register_extension(EchoExtension())
    data = {
        "arazzo": "1.1.0",
        "info": {"title": "Runtime assert", "version": "0.1.0"},
        "sourceDescriptions": [{"name": "api", "url": "./openapi.yaml", "type": "openapi"}],
        "workflows": [
            {
                "workflowId": "assertFlow",
                "steps": [
                    {
                        "stepId": "echo",
                        "x-company-echo": {"value": "$inputs.value"},
                        "x-ae-assert": [{"actual": "$echo.value", "equals": "$inputs.value"}],
                    }
                ],
                "outputs": {"value": "$steps.echo.outputs.value"},
            }
        ],
    }

    result = ArazzoRunner.from_dict(data, registry=registry).run("assertFlow", inputs={"value": "ok"})

    assert result.success
    assert result.outputs == {"value": "ok"}
    assert CoreEventType.ASSERTION_PASSED in [event.type for event in result.events]
