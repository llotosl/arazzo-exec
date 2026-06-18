from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from arazzo_exec.core.errors import ArazzoParseError


def load_json_file(path: str | Path) -> Any:
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except Exception as exc:
        raise ArazzoParseError(f"Failed to read JSON file {path}: {exc}") from exc
