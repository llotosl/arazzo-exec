from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path
from typing import Any

import yaml

from .utils import DevSpecError, find_feature_arazzo, info, redocly_command, run_process


def _run_redocly_lint(path: Path, feature_dir: Path, config: Path | None, *, allow_arazzo_unsupported: bool = False) -> bool:
    command = redocly_command() + ["lint", str(path)]
    if config and config.exists():
        command.extend(["--config", str(config)])
    info("$ " + " ".join(command))
    completed = subprocess.run(command, cwd=feature_dir, text=True, capture_output=True)
    if completed.stdout:
        print(completed.stdout, end="")
    if completed.stderr:
        print(completed.stderr, end="", file=sys.stderr)
    if completed.returncode == 0:
        return True
    combined = (completed.stdout or "") + "\n" + (completed.stderr or "")
    if allow_arazzo_unsupported and "Unsupported specification" in combined:
        info("Redocly did not recognize this Arazzo version. Falling back to dev-spec Arazzo 1.1 structural validation.")
        return False
    raise DevSpecError(f"Redocly lint failed for {path}")


def _internal_arazzo_11_validation(path: Path) -> None:
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise DevSpecError("Arazzo document must be a YAML object")
    version = str(data.get("arazzo", ""))
    if version not in {"1.1.0", "1.0.1"}:
        raise DevSpecError(f"Unsupported Arazzo version for dev-spec profile: {version}")
    sources = data.get("sourceDescriptions")
    if not isinstance(sources, list) or not sources:
        raise DevSpecError("Arazzo document must have sourceDescriptions")
    source_names: set[str] = set()
    for source in sources:
        if not isinstance(source, dict):
            raise DevSpecError("Each sourceDescription must be an object")
        name = source.get("name")
        url = source.get("url")
        source_type = source.get("type")
        if not isinstance(name, str) or not name:
            raise DevSpecError("Each sourceDescription must have a name")
        if name in source_names:
            raise DevSpecError(f"Duplicate sourceDescription name: {name}")
        source_names.add(name)
        if not isinstance(url, str) or not url:
            raise DevSpecError(f"sourceDescription {name} must have a url")
        if source_type not in {"openapi", "asyncapi", "arazzo"}:
            raise DevSpecError(f"sourceDescription {name} has unsupported type: {source_type}")
    workflows = data.get("workflows")
    if not isinstance(workflows, list) or not workflows:
        raise DevSpecError("Arazzo document must contain workflows")
    for workflow in workflows:
        if not isinstance(workflow, dict):
            raise DevSpecError("Each workflow must be an object")
        workflow_id = workflow.get("workflowId")
        if not isinstance(workflow_id, str) or not workflow_id:
            raise DevSpecError("Each workflow must have workflowId")
        steps = workflow.get("steps")
        if not isinstance(steps, list) or not steps:
            raise DevSpecError(f"Workflow {workflow_id} must contain steps")
        step_ids: set[str] = set()
        for step in steps:
            if not isinstance(step, dict):
                raise DevSpecError(f"Workflow {workflow_id} contains a non-object step")
            step_id = step.get("stepId")
            if not isinstance(step_id, str) or not step_id:
                raise DevSpecError(f"Workflow {workflow_id} has a step without stepId")
            if step_id in step_ids:
                raise DevSpecError(f"Workflow {workflow_id} has duplicate stepId: {step_id}")
            step_ids.add(step_id)
            has_standard = any(key in step for key in ["operationId", "operationPath", "channelPath", "workflowId"])
            has_extension = any(key in step for key in ["x-devspec-temporal", "x-devspec-db", "x-devspec-job"])
            if not has_standard and not has_extension:
                raise DevSpecError(f"Step {step_id} must be a standard Arazzo step or a dev-spec extension step")
            for dep in step.get("dependsOn", []) or []:
                if isinstance(dep, str) and dep not in step_ids:
                    # Forward references across workflows can be valid Arazzo, but for local dev-spec profile we keep intra-workflow dependencies simple.
                    raise DevSpecError(f"Step {step_id} depends on unknown or later step {dep}; dev-spec profile requires earlier same-workflow dependencies")
    info("dev-spec Arazzo structural validation completed.")


def validate_feature(feature_dir: Path) -> None:
    feature_dir = feature_dir.resolve()
    if not feature_dir.exists():
        raise DevSpecError(f"Feature directory does not exist: {feature_dir}")
    config = feature_dir / "redocly.yaml"
    openapi = feature_dir / "contracts" / "openapi.feature.yaml"
    asyncapi = feature_dir / "contracts" / "asyncapi.feature.yaml"
    arazzo = find_feature_arazzo(feature_dir)
    for path in [openapi, asyncapi]:
        if not path.exists():
            raise DevSpecError(f"Expected contract file does not exist: {path}")
        _run_redocly_lint(path, feature_dir, config)
    if not arazzo.exists():
        raise DevSpecError(f"Expected Arazzo file does not exist: {arazzo}")
    redocly_validated = _run_redocly_lint(arazzo, feature_dir, config, allow_arazzo_unsupported=True)
    if not redocly_validated:
        _internal_arazzo_11_validation(arazzo)
    info("Contract validation completed.")


def run_schemathesis(feature_dir: Path, *, base_url: str | None = None, max_examples: int | None = None, seed: int | None = None) -> None:
    feature_dir = feature_dir.resolve()
    openapi = feature_dir / "contracts" / "openapi.feature.yaml"
    arazzo = find_feature_arazzo(feature_dir)
    config = yaml.safe_load(arazzo.read_text(encoding="utf-8")) or {}
    devspec = config.get("x-devspec-schemathesis", {}) if isinstance(config, dict) else {}
    if not isinstance(devspec, dict):
        devspec = {}
    if devspec.get("enabled", True) is False:
        info("Schemathesis is disabled by x-devspec-schemathesis.enabled=false")
        return
    runtime = config.get("x-devspec-runtime", {}) if isinstance(config, dict) else {}
    if not isinstance(runtime, dict):
        runtime = {}
    url = base_url or runtime.get("baseUrl") or os.environ.get("DEV_SPEC_BASE_URL")
    if not url:
        raise DevSpecError("base-url is required for Schemathesis")
    examples = max_examples or int(devspec.get("maxExamples") or 20)
    selected_seed = seed if seed is not None else int(devspec.get("seed") or 1)
    command = ["schemathesis", "run", str(openapi), "--url", str(url), "--max-examples", str(examples), "--seed", str(selected_seed)]
    run_process(command, cwd=feature_dir)
