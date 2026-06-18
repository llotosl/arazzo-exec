from __future__ import annotations

import re
from typing import Any

_STEP_OUTPUT_RE = re.compile(r"\$steps\.([A-Za-z_][A-Za-z0-9_-]*)\.outputs(?:\.|\b)")


def referenced_step_outputs(value: Any) -> set[str]:
    refs: set[str] = set()
    _collect_refs(value, refs)
    return refs


def _collect_refs(value: Any, refs: set[str]) -> None:
    if isinstance(value, str):
        refs.update(match.group(1) for match in _STEP_OUTPUT_RE.finditer(value))
    elif isinstance(value, dict):
        for item in value.values():
            _collect_refs(item, refs)
    elif isinstance(value, (list, tuple)):
        for item in value:
            _collect_refs(item, refs)
