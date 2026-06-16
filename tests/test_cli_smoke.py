from __future__ import annotations

import subprocess
import sys


def run_module(module: str, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-m", module, *args],
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        check=False,
    )


def test_arazzo_exec_doctor_module_runs() -> None:
    completed = run_module("arazzo_exec.cli", "doctor")
    assert completed.returncode == 0, completed.stderr
    assert "python" in completed.stdout


def test_devspec_doctor_module_runs() -> None:
    completed = run_module("devspec.cli", "doctor")
    assert completed.returncode == 0, completed.stderr
    assert "uv" in completed.stdout
    assert "arazzo-exec" in completed.stdout
