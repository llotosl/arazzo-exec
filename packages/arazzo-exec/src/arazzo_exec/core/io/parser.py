from __future__ import annotations

from pathlib import Path
from typing import Any, Mapping

import yaml

from arazzo_exec.core.ast import ArazzoDocument
from arazzo_exec.core.errors import ArazzoParseError
from arazzo_exec.core.mapping.raw import load_arazzo_document


def parse_arazzo_dict(data: Mapping[str, Any], *, path: str | Path | None = None) -> ArazzoDocument:
    return load_arazzo_document(data, path=path)


def parse_arazzo_path(path: str | Path) -> ArazzoDocument:
    resolved = Path(path).resolve()
    try:
        data = yaml.safe_load(resolved.read_text(encoding="utf-8")) or {}
    except Exception as exc:
        raise ArazzoParseError(f"Failed to parse Arazzo document {resolved}: {exc}") from exc
    if not isinstance(data, Mapping):
        raise ArazzoParseError("Arazzo document must be an object")
    return parse_arazzo_dict(data, path=resolved)
