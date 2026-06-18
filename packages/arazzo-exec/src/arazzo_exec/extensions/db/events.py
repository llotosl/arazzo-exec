from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum


class DbEventType(StrEnum):
    DB_QUERY_STARTED = "db.query.started"
    DB_QUERY_COMPLETED = "db.query.completed"
    DB_ASSERTION_PASSED = "db.assertion.passed"
    DB_ASSERTION_FAILED = "db.assertion.failed"


@dataclass(frozen=True, slots=True)
class DbQueryStartedPayload:
    connection: str | None
    statement_kind: str


@dataclass(frozen=True, slots=True)
class DbQueryCompletedPayload:
    connection: str | None
    row_count: int | None
