from __future__ import annotations

import re
from pathlib import Path


class DevSpecError(RuntimeError):
    pass


def slugify(feature_id: str, title: str) -> str:
    raw = f"{feature_id}-{title}".strip().lower()
    raw = re.sub(r"[^a-z0-9]+", "-", raw)
    raw = re.sub(r"-+", "-", raw).strip("-")
    if not raw:
        raise DevSpecError("Feature id and title produced an empty slug")
    return raw


def write_text(path: Path, content: str, overwrite: bool = False) -> None:
    if path.exists() and not overwrite:
        raise DevSpecError(f"File already exists: {path}. Use --force to overwrite.")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
