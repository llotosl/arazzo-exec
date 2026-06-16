from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path
from typing import Any

import yaml

from .utils import ArazzoExecError, find_feature_arazzo, info, redocly_command, run_process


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
        info("Redocly did not recognize this Arazzo version. Falling back to arazzo-exec Arazzo 1.1 structural validation.")
        return False
    raise ArazzoExecError(f"Redocly lint failed for {path}")


def _reject_deprecated_extensions(data: Any, *, path: str = "$") -> None:
    if isinstance(data, dict):
        for key, value in data.items():
            if isinstance(key, str) and (key == "x-devspec" or key.startswith("x-devspec-")):
                raise ArazzoExecError(f"Deprecated devspec extension is not supported at {path}.{key}")
            _reject_deprecated_extensions(value, path=f"{path}.{key}")
    elif isinstance(data, list):
        for index, value in enumerate(data):
            _reject_deprecated_extensions(value, path=f"{path}[{index}]")


def _load_arazzo(path: Path) -> dict[str, Any]:
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ArazzoExecError("Arazzo document must be a YAML object")
    _reject_deprecated_extensions(data)
    return data


def _is_arazzo_file(path: Path) -> bool:
    return ".arazzo." in path.name


def _internal_arazzo_11_validation(path: Path) -> None:
    data = _load_arazzo(path)
    version = str(data.get("arazzo", ""))
    if version not in {"1.1.0", "1.0.1"}:
        raise ArazzoExecError(f"Unsupported Arazzo version for arazzo-exec profile: {version}")
    sources = data.get("sourceDescriptions")
    if not isinstance(sources, list) or not sources:
        raise ArazzoExecError("Arazzo document must have sourceDescriptions")
    source_names: set[str] = set()
    for source in sources:
        if not isinstance(source, dict):
            raise ArazzoExecError("Each sourceDescription must be an object")
        name = source.get("name")
        url = source.get("url")
        source_type = source.get("type")
        if not isinstance(name, str) or not name:
            raise ArazzoExecError("Each sourceDescription must have a name")
        if name in source_names:
            raise ArazzoExecError(f"Duplicate sourceDescription name: {name}")
        source_names.add(name)
        if not isinstance(url, str) or not url:
            raise ArazzoExecError(f"sourceDescription {name} must have a url")
        if source_type not in {"openapi", "asyncapi", "arazzo"}:
            raise ArazzoExecError(f"sourceDescription {name} has unsupported type: {source_type}")
    workflows = data.get("workflows")
    if not isinstance(workflows, list) or not workflows:
        raise ArazzoExecError("Arazzo document must contain workflows")
    for workflow in workflows:
        if not isinstance(workflow, dict):
            raise ArazzoExecError("Each workflow must be an object")
        workflow_id = workflow.get("workflowId")
        if not isinstance(workflow_id, str) or not workflow_id:
            raise ArazzoExecError("Each workflow must have workflowId")
        steps = workflow.get("steps")
        if not isinstance(steps, list) or not steps:
            raise ArazzoExecError(f"Workflow {workflow_id} must contain steps")
        step_ids: set[str] = set()
        for step in steps:
            if not isinstance(step, dict):
                raise ArazzoExecError(f"Workflow {workflow_id} contains a non-object step")
            step_id = step.get("stepId")
            if not isinstance(step_id, str) or not step_id:
                raise ArazzoExecError(f"Workflow {workflow_id} has a step without stepId")
            if step_id in step_ids:
                raise ArazzoExecError(f"Workflow {workflow_id} has duplicate stepId: {step_id}")
            step_ids.add(step_id)
            has_standard = any(key in step for key in ["operationId", "operationPath", "channelPath", "workflowId"])
            has_extension = any(key in step for key in ["x-ae-temporal", "x-ae-db", "x-ae-job"])
            if not has_standard and not has_extension:
                raise ArazzoExecError(f"Step {step_id} must be a standard Arazzo step or an x-ae extension step")
            for dep in step.get("dependsOn", []) or []:
                if isinstance(dep, str) and dep not in step_ids:
                    # Forward references across workflows can be valid Arazzo, but for local arazzo-exec profile we keep intra-workflow dependencies simple.
                    raise ArazzoExecError(f"Step {step_id} depends on unknown or later step {dep}; arazzo-exec profile requires earlier same-workflow dependencies")
    info("arazzo-exec Arazzo structural validation completed.")


def _validate_arazzo_file(arazzo: Path, config: Path | None = None) -> None:
    _reject_deprecated_extensions(_load_arazzo(arazzo))
    redocly_validated = _run_redocly_lint(arazzo, arazzo.parent, config, allow_arazzo_unsupported=True)
    if not redocly_validated:
        _internal_arazzo_11_validation(arazzo)


def validate_feature(feature_dir_or_file: Path) -> None:
    target = feature_dir_or_file.resolve()
    if not target.exists():
        raise ArazzoExecError(f"Path does not exist: {target}")
    if target.is_file():
        if _is_arazzo_file(target):
            _validate_arazzo_file(target)
        else:
            _run_redocly_lint(target, target.parent, None)
        info("Contract validation completed.")
        return
    feature_dir = target
    config = feature_dir / "redocly.yaml"
    openapi = feature_dir / "contracts" / "openapi.feature.yaml"
    asyncapi = feature_dir / "contracts" / "asyncapi.feature.yaml"
    arazzo = find_feature_arazzo(feature_dir)
    for path in [openapi, asyncapi]:
        if not path.exists():
            raise ArazzoExecError(f"Expected contract file does not exist: {path}")
        _run_redocly_lint(path, feature_dir, config)
    if not arazzo.exists():
        raise ArazzoExecError(f"Expected Arazzo file does not exist: {arazzo}")
    _validate_arazzo_file(arazzo, config)
    info("Contract validation completed.")


def run_schemathesis(feature_dir: Path, *, base_url: str | None = None, max_examples: int | None = None, seed: int | None = None) -> None:
    feature_dir = feature_dir.resolve()
    openapi = feature_dir / "contracts" / "openapi.feature.yaml"
    arazzo = find_feature_arazzo(feature_dir)
    config = yaml.safe_load(arazzo.read_text(encoding="utf-8")) or {}
    schemathesis_config = config.get("x-ae-schemathesis", {}) if isinstance(config, dict) else {}
    if not isinstance(schemathesis_config, dict):
        schemathesis_config = {}
    if schemathesis_config.get("enabled", True) is False:
        info("Schemathesis is disabled by x-ae-schemathesis.enabled=false")
        return
    runtime = config.get("x-ae-runtime", {}) if isinstance(config, dict) else {}
    if not isinstance(runtime, dict):
        runtime = {}
    url = base_url or runtime.get("baseUrl") or os.environ.get("AE_BASE_URL")
    if not url:
        raise ArazzoExecError("base-url is required for Schemathesis")
    examples = max_examples or int(schemathesis_config.get("maxExamples") or 20)
    selected_seed = seed if seed is not None else int(schemathesis_config.get("seed") or 1)
    command = ["schemathesis", "run", str(openapi), "--url", str(url), "--max-examples", str(examples), "--seed", str(selected_seed)]
    run_process(command, cwd=feature_dir)
