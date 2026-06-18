from __future__ import annotations

import contextlib
import io
import os
import subprocess
import sys
from pathlib import Path


def run_module(module: str, *args: str, cwd: Path | None = None) -> subprocess.CompletedProcess[str]:
    if module != "arazzo_exec.cli":
        raise AssertionError(f"Unsupported module in smoke test: {module}")
    from arazzo_exec.cli.main import main

    previous_cwd = Path.cwd()
    stdout = io.StringIO()
    stderr = io.StringIO()
    returncode = 0
    try:
        if cwd is not None:
            os.chdir(cwd)
        with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
            try:
                main(list(args))
            except SystemExit as exc:
                returncode = int(exc.code or 0)
    except BaseException as exc:  # noqa: BLE001 - keep subprocess-like failure surface.
        returncode = 2
        stderr.write(str(exc))
    finally:
        os.chdir(previous_cwd)
    return subprocess.CompletedProcess(
        args=[sys.executable, "-m", module, *args],
        returncode=returncode,
        stdout=stdout.getvalue(),
        stderr=stderr.getvalue(),
    )


def test_arazzo_exec_doctor_module_runs() -> None:
    completed = run_module("arazzo_exec.cli", "doctor")
    assert completed.returncode == 0, completed.stderr
    assert "python" in completed.stdout


def test_arazzo_exec_extensions_module_runs() -> None:
    completed = run_module("arazzo_exec.cli", "extensions")
    assert completed.returncode == 0, completed.stderr
    assert "operation resolvers" in completed.stdout


def test_arazzo_exec_core_cli_commands(tmp_path: Path) -> None:
    import yaml

    workflow = tmp_path / "workflow.arazzo.yaml"
    workflow.write_text(
        yaml.safe_dump(
            {
                "arazzo": "1.1.0",
                "info": {"title": "CLI", "version": "0.1.0"},
                "sourceDescriptions": [{"name": "api", "url": "./openapi.yaml", "type": "openapi"}],
                "workflows": [
                    {
                        "workflowId": "cliFlow",
                        "steps": [{"stepId": "job", "x-ae-job": {"command": ["python", "--version"]}}],
                        "outputs": {"exitCode": "$steps.job.outputs.exitCode"},
                    }
                ],
            },
            sort_keys=False,
        ),
        encoding="utf-8",
    )

    listed = run_module("arazzo_exec.cli", "list-workflows", str(workflow))
    assert listed.returncode == 0, listed.stderr
    assert "cliFlow" in listed.stdout

    validated = run_module("arazzo_exec.cli", "validate", str(workflow))
    assert validated.returncode == 0, validated.stderr + validated.stdout

    inspected = run_module("arazzo_exec.cli", "inspect", str(workflow), "--workflow", "cliFlow")
    assert inspected.returncode == 0, inspected.stderr
    assert "jobs.local" in inspected.stdout

    executed = run_module("arazzo_exec.cli", "run", str(workflow), "--workflow", "cliFlow")
    assert executed.returncode == 0, executed.stderr + executed.stdout
    assert '"success": true' in executed.stdout
