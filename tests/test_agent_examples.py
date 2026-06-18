from __future__ import annotations

import importlib
import sys
from pathlib import Path

from arazzo_exec import ArazzoRunner
from arazzo_exec.core.io import parse_arazzo_path
from arazzo_exec.core.validation.runner import build_validation_pipeline
from arazzo_exec.extensions import build_default_registry


ROOT = Path(__file__).resolve().parents[1]


def assert_valid(workflow_path: Path, registry) -> None:
    document = parse_arazzo_path(workflow_path)
    result = build_validation_pipeline(registry).validate(document)
    assert result.ok, "\n".join(f"{item.code}: {item.message}" for item in result.diagnostics)


def test_openapi_dry_run_example_validates_and_runs() -> None:
    example = ROOT / "examples" / "openapi-dry-run"
    workflow_path = example / "workflow.arazzo.yaml"
    registry = build_default_registry()

    assert_valid(workflow_path, registry)
    runner = ArazzoRunner.from_path(workflow_path, registry=registry)
    result = runner.run(
        "happyPath",
        inputs={"customerId": "cust_1001", "amountCents": 1299},
        runtime={"security": {"dryRun": True}},
    )

    assert result.success
    assert result.outputs["dryRun"] is True


def test_asyncapi_inmemory_example_validates_and_runs() -> None:
    example = ROOT / "examples" / "asyncapi-inmemory"
    workflow_path = example / "workflow.arazzo.yaml"
    registry = build_default_registry()

    assert_valid(workflow_path, registry)
    runner = ArazzoRunner.from_path(workflow_path, registry=registry)
    result = runner.run("eventFlow", inputs={"orderId": "order_1001"})

    assert result.success
    assert result.outputs["orderId"] == "order_1001"


def test_custom_extension_example_validates_and_runs() -> None:
    example = ROOT / "examples" / "custom-extension"
    sys.path.insert(0, str(example))
    try:
        extension_cls = importlib.import_module("example_company_arazzo_ext").CompanyChecksExtension
    finally:
        sys.path.remove(str(example))

    registry = build_default_registry().register_extension(extension_cls())
    workflow_path = example / "specs" / "workflow.arazzo.yaml"
    assert_valid(workflow_path, registry)

    result = ArazzoRunner.from_path(workflow_path, registry=registry).run("customExtensionFlow", inputs={"status": "READY"})

    assert result.success
    assert result.outputs["success"] is True
    assert result.outputs["actual"] == "READY"


def test_operation_resolver_example_inspects_and_runs() -> None:
    example = ROOT / "examples" / "operation-resolver"
    sys.path.insert(0, str(example))
    try:
        extension_cls = importlib.import_module("company_graphql_ext").GraphQLExtension
    finally:
        sys.path.remove(str(example))

    registry = build_default_registry().register_extension(extension_cls())
    workflow_path = example / "specs" / "workflow.arazzo.yaml"
    assert_valid(workflow_path, registry)

    result = ArazzoRunner.from_path(workflow_path, registry=registry).run("graphqlFlow", inputs={"userId": "ada"})

    assert result.success
    assert result.outputs["operation"] == "GetUser"
    assert result.outputs["email"] == "ada@example.com"
