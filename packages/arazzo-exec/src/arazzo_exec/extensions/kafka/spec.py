from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Mapping


@dataclass(frozen=True, slots=True)
class KafkaStepSpec:
    connection: str = "default"
    bootstrap_servers: str | None = None
    bootstrap_servers_env: str | None = None
    topic: str | None = None
    group_id: str = "arazzo-exec"
    key: Any | None = None
    payload: Any | None = None
    headers: Mapping[str, Any] = field(default_factory=dict)
