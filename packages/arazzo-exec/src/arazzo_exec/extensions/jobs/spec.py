from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Mapping


@dataclass(frozen=True, slots=True)
class JobStepSpec:
    command: tuple[Any, ...] = ()
    env: Mapping[str, Any] = field(default_factory=dict)
    timeout_ms: int = 60000
