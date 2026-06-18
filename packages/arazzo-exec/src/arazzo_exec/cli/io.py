from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import yaml


def load_object(path: Path | None) -> dict[str, Any]:
    if path is None:
        return {}
    text = path.read_text(encoding="utf-8")
    if path.suffix.lower() == ".json":
        value = json.loads(text)
    else:
        value = yaml.safe_load(text) or {}
    if not isinstance(value, dict):
        raise ValueError(f"{path} must contain an object")
    return value


def parse_json_object(value: str | None) -> dict[str, Any]:
    if not value:
        return {}
    parsed = json.loads(value)
    if not isinstance(parsed, dict):
        raise ValueError("JSON value must be an object")
    return parsed
