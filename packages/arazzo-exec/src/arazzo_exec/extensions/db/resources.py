from __future__ import annotations

import os
import sqlite3
import threading
from dataclasses import dataclass, field
from typing import Any, Mapping

from arazzo_exec.core.errors import ArazzoExecutionError
from arazzo_exec.core.execution.resources import ResourceContext, RuntimeResource


@dataclass(slots=True)
class ManagedSqliteConnection:
    name: str
    dsn: str
    connection: sqlite3.Connection
    lock: threading.RLock = field(default_factory=threading.RLock)

    def close(self) -> None:
        with self.lock:
            self.connection.close()


@dataclass(slots=True)
class DatabaseResource(RuntimeResource):
    """Starts run-scoped database handles declared under x-ae-runtime.database.

    The first implementation intentionally focuses on SQLite because it gives us
    deterministic integration-style tests without Docker. Postgres/MySQL can later
    add pooled resources behind the same ResourceStore keys.
    """

    _started_keys: list[str] = field(default_factory=list)

    @property
    def name(self) -> str:
        return "db.runtime"

    def should_start(self, context: ResourceContext) -> bool:
        connections = _database_runtime(context.runtime).get("connections")
        return isinstance(connections, Mapping) and bool(connections)

    async def start(self, context: ResourceContext) -> None:
        database_runtime = _database_runtime(context.runtime)
        connections = database_runtime.get("connections")
        if not isinstance(connections, Mapping):
            return
        for name, raw_config in connections.items():
            if not isinstance(raw_config, Mapping):
                continue
            connection_name = str(name)
            dsn = _resolve_runtime_dsn(raw_config)
            if not dsn.startswith("sqlite://"):
                context.resources.set(f"db.dsn.{connection_name}", dsn)
                self._started_keys.append(f"db.dsn.{connection_name}")
                continue
            managed = _open_sqlite_connection(connection_name, dsn)
            for statement in _init_statements(raw_config):
                with managed.lock:
                    managed.connection.execute(statement)
                    managed.connection.commit()
            key = f"db.connection.{connection_name}"
            context.resources.set(key, managed)
            context.resources.set(f"db.dsn.{connection_name}", dsn)
            self._started_keys.extend((key, f"db.dsn.{connection_name}"))

    async def stop(self, context: ResourceContext) -> None:
        for key in reversed(self._started_keys):
            value = context.resources.remove(key)
            if isinstance(value, ManagedSqliteConnection):
                value.close()
        self._started_keys.clear()


def _database_runtime(runtime: Mapping[str, Any]) -> Mapping[str, Any]:
    value = runtime.get("database")
    return value if isinstance(value, Mapping) else {}


def _resolve_runtime_dsn(config: Mapping[str, Any]) -> str:
    dsn_env = config.get("dsnEnv") or config.get("dsn_env")
    dsn = os.environ.get(str(dsn_env)) if dsn_env else None
    dsn = dsn or config.get("dsn")
    if not dsn:
        raise ArazzoExecutionError("database.connections entry requires dsn or dsnEnv")
    return str(dsn)


def _init_statements(config: Mapping[str, Any]) -> tuple[str, ...]:
    raw = config.get("init") or config.get("initSql") or ()
    if isinstance(raw, str):
        return (raw,)
    if isinstance(raw, (list, tuple)):
        return tuple(str(item) for item in raw)
    return ()


def _open_sqlite_connection(name: str, dsn: str) -> ManagedSqliteConnection:
    database = _sqlite_database_path(dsn)
    connection = sqlite3.connect(database, check_same_thread=False)
    connection.row_factory = sqlite3.Row
    return ManagedSqliteConnection(name=name, dsn=dsn, connection=connection)


def _sqlite_database_path(dsn: str) -> str:
    if dsn == "sqlite:///:memory:":
        return ":memory:"
    if dsn.startswith("sqlite:///"):
        return dsn[len("sqlite:///") - 1 :]
    raise ArazzoExecutionError(f"Unsupported SQLite DSN: {dsn}")


__all__ = ["DatabaseResource", "ManagedSqliteConnection"]
