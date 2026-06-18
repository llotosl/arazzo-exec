from __future__ import annotations

from typing import Any

from .retort import DataclassMapper, default_mapper


def dump_dataclass(value: Any, mapper: DataclassMapper | None = None) -> Any:
    return (mapper or default_mapper()).dump(value)
