from __future__ import annotations

from pathlib import Path
from typing import Any, Mapping

from .core import ArazzoRunner, WorkflowResult
from .extensions import build_default_registry


def run_arazzo(
    file: str | Path,
    *,
    workflow_id: str | None = None,
    inputs: Mapping[str, Any] | None = None,
    runtime: Mapping[str, Any] | None = None,
    parallel: bool | None = None,
    raise_on_error: bool = False,
) -> WorkflowResult:
    """Execute an Arazzo workflow with the new core runner.

    This is intentionally a thin convenience wrapper, not the old feature-directory
    PoC API. Use :class:`arazzo_exec.ArazzoRunner` for full SDK control.
    """

    runner = ArazzoRunner.from_path(Path(file), registry=build_default_registry())
    return runner.run(
        workflow_id,
        inputs=dict(inputs or {}),
        runtime=dict(runtime or {}),
        parallel=parallel,
        raise_on_error=raise_on_error,
    )


__all__ = ["run_arazzo"]
