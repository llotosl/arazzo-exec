from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Mapping


@dataclass(frozen=True, slots=True)
class ContainerConfig:
    name: str
    kind: str
    image: str | None = None
    values: Mapping[str, Any] | None = None


__all__ = ["ContainerConfig"]
