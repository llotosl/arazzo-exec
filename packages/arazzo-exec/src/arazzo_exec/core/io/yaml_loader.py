from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

from arazzo_exec.core.errors import ArazzoParseError


def load_yaml_file(path: str | Path) -> Any:
    try:
        return yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    except Exception as exc:
        raise ArazzoParseError(f"Failed to read YAML file {path}: {exc}") from exc
