from __future__ import annotations

from pathlib import Path
from typing import Any, Mapping

from arazzo_exec.core.ast import ArazzoDocument
from arazzo_exec.core.errors import ArazzoParseError


def load_arazzo_document(raw: Mapping[str, Any], *, path: str | Path | None = None) -> ArazzoDocument:
    if not isinstance(raw, Mapping):
        raise ArazzoParseError("Arazzo document must be an object")
    return ArazzoDocument.from_raw(raw, path=Path(path) if path is not None else None)


def dump_arazzo_document(document: ArazzoDocument) -> dict[str, Any]:
    return dict(document.raw)
