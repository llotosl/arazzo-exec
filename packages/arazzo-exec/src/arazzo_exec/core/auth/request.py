from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Mapping


@dataclass(frozen=True, slots=True)
class AuthRequest:
    source_name: str
    source_type: str
    operation_id: str | None
    operation: Mapping[str, Any]
    step_id: str
    runtime: Mapping[str, Any] = field(default_factory=dict)
    security: object | None = None
