from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Mapping


@dataclass(frozen=True, slots=True)
class TemporalStepSpec:
    action: str | None = None
    workflow: str | None = None
    activity: str | None = None
    task_queue: str | None = None
    workflow_id: str | None = None
    args: tuple[Any, ...] = ()
    input: Mapping[str, Any] = field(default_factory=dict)
    activities: tuple[str, ...] = ()
    timeout_ms: int = 30000
