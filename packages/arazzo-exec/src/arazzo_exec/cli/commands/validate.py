from __future__ import annotations

from pathlib import Path

from arazzo_exec.cli.registry import build_cli_registry

from arazzo_exec.core.io import parse_arazzo_path
from arazzo_exec.core.validation.runner import build_validation_pipeline


def command_validate(args) -> int:
    document = parse_arazzo_path(Path(args.file))
    registry = build_cli_registry(args)
    result = build_validation_pipeline(registry).validate(document)
    for diagnostic in result.diagnostics:
        print(f"{diagnostic.severity} {diagnostic.code} {diagnostic.pointer}: {diagnostic.message}")
    if not result.diagnostics:
        print("ok")
    return 0 if result.ok else 1
