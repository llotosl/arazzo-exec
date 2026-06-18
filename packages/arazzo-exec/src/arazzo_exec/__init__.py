from __future__ import annotations

from pathlib import Path
from typing import Any, Mapping

from .core import (
    ArazzoDocument,
    ArazzoExtension,
    ArazzoRunner,
    AsyncArazzoRunner,
    CoreEventType,
    EventBus,
    EventReader,
    EventRecorder,
    ExtensionLoadError,
    ExtensionRegistry,
    JsonlEventLog,
    JsonlEventSink,
    MemorySourceLoader,
    RuntimeServices,
    load_extension_reference,
    register_entry_point_extensions,
    register_extension_references,
    StepExecutor,
    StepResult,
    ValidationResult,
    WorkflowResult,
    build_core_registry,
    build_validation_pipeline,
    parse_arazzo_data,
    parse_arazzo_dict,
    parse_arazzo_path,
)
from .executor import run_arazzo
from .extensions import build_default_registry, default_extension_registry

__version__ = "0.1.0"


def run(
    file: str | Path,
    *,
    workflow_id: str | None = None,
    inputs: Mapping[str, Any] | None = None,
    runtime: Mapping[str, Any] | None = None,
    parallel: bool | None = None,
    raise_on_error: bool = False,
) -> WorkflowResult:
    return run_arazzo(
        file,
        workflow_id=workflow_id,
        inputs=inputs,
        runtime=runtime,
        parallel=parallel,
        raise_on_error=raise_on_error,
    )


__all__ = [
    "ArazzoDocument",
    "ArazzoExtension",
    "ArazzoRunner",
    "AsyncArazzoRunner",
    "CoreEventType",
    "EventBus",
    "EventReader",
    "JsonlEventLog",
    "EventRecorder",
    "ExtensionLoadError",
    "load_extension_reference",
    "register_entry_point_extensions",
    "register_extension_references",
    "ExtensionRegistry",
    "JsonlEventSink",
    "MemorySourceLoader",
    "RuntimeServices",
    "StepExecutor",
    "StepResult",
    "ValidationResult",
    "WorkflowResult",
    "build_core_registry",
    "build_default_registry",
    "build_validation_pipeline",
    "default_extension_registry",
    "parse_arazzo_data",
    "parse_arazzo_dict",
    "parse_arazzo_path",
    "run",
    "run_arazzo",
]
