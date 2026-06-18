from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Mapping


@dataclass(frozen=True, slots=True)
class DbStepSpec:
    connection: str | None = None
    dsn: str | None = None
    dsn_env: str | None = None
    sql: str | None = None
    query_one: str | None = None
    query_many: str | None = None
    execute: str | None = None
    args: Mapping[str, Any] = field(default_factory=dict)
    expect: Mapping[str, Any] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class DbAssertSpec(DbStepSpec):
    name: str = "db.assert"
