from __future__ import annotations

import asyncio
import os
import re
import sqlite3
from dataclasses import dataclass
from typing import Any, Mapping
from urllib.parse import urlparse

from arazzo_exec.core.errors import ArazzoExecutionError
from arazzo_exec.core.events import EventSeverity, ExecutionEvent
from arazzo_exec.core.execution import StepExecutionRequest, StepResult
from arazzo_exec.core.extensions import StepExecutor

from .events import DbEventType, DbQueryCompletedPayload, DbQueryStartedPayload
from .resources import ManagedSqliteConnection
from .spec import DbStepSpec


@dataclass(frozen=True, slots=True)
class DbQueryResultData:
    row: Mapping[str, Any] | None
    rows: tuple[Mapping[str, Any], ...]
    row_count: int | None


class DbStepExecutor(StepExecutor):
    async def execute(self, request: StepExecutionRequest, spec: object | None) -> StepResult:
        if not isinstance(spec, DbStepSpec):
            raise ArazzoExecutionError("x-ae-db spec did not load as DbStepSpec")
        evaluator = request.evaluator()
        sql = statement_from_spec(spec)
        if not sql:
            raise ArazzoExecutionError("x-ae-db requires sql, queryOne, queryMany, or execute")
        resolved_args = evaluator.evaluate(dict(spec.args))
        statement_kind = "query_many" if spec.query_many else "execute" if spec.execute else "query_one"
        await request.services.event_bus.emit(
            ExecutionEvent.create(
                run_id=request.run_state.run_id,
                type=DbEventType.DB_QUERY_STARTED,
                severity=EventSeverity.INFO,
                workflow_id=request.workflow.workflow_id,
                step_id=request.step.step_id,
                attempt=request.attempt_state.attempt,
                payload=DbQueryStartedPayload(connection=spec.connection, statement_kind=statement_kind),
            )
        )
        result = await run_db_statement_for_request(request, spec, str(sql), resolved_args, statement_kind)
        await request.services.event_bus.emit(
            ExecutionEvent.create(
                run_id=request.run_state.run_id,
                type=DbEventType.DB_QUERY_COMPLETED,
                severity=EventSeverity.INFO,
                workflow_id=request.workflow.workflow_id,
                step_id=request.step.step_id,
                attempt=request.attempt_state.attempt,
                payload=DbQueryCompletedPayload(connection=spec.connection, row_count=result.row_count),
            )
        )
        if spec.expect:
            for key, expected_expression in spec.expect.items():
                expected = evaluator.evaluate(expected_expression)
                actual = result.row.get(key) if result.row is not None else None
                if actual != expected:
                    raise ArazzoExecutionError(f"DB expectation failed for {key!r}: expected {expected!r}, got {actual!r}")
        outputs = {"row": result.row, "rows": list(result.rows), "rowCount": result.row_count}
        if result.row:
            outputs.update(result.row)
        return StepResult.succeeded(
            request.step.step_id,
            outputs=outputs,
            data=result,
            namespaces={"db": {"row": result.row, "rows": list(result.rows), "rowCount": result.row_count}},
        )



async def run_db_statement_for_request(
    request: StepExecutionRequest,
    spec: DbStepSpec,
    sql: str,
    args: Mapping[str, Any],
    statement_kind: str,
) -> DbQueryResultData:
    managed = _managed_connection_for_request(request, spec)
    if managed is not None:
        return await asyncio.to_thread(_run_managed_sqlite_statement, managed, sql, args, statement_kind)
    dsn = _dsn_for_request(request, spec)
    return await asyncio.to_thread(_run_db_statement, dsn, sql, args, statement_kind)


def _connection_name(spec: DbStepSpec) -> str:
    return spec.connection or "default"


def _managed_connection_for_request(request: StepExecutionRequest, spec: DbStepSpec) -> ManagedSqliteConnection | None:
    value = request.resources.get(f"db.connection.{_connection_name(spec)}")
    return value if isinstance(value, ManagedSqliteConnection) else None


def _dsn_for_request(request: StepExecutionRequest, spec: DbStepSpec) -> str:
    resource_dsn = request.resources.get(f"db.dsn.{_connection_name(spec)}")
    if resource_dsn is not None:
        return str(resource_dsn)
    return _resolve_dsn(spec, request.run_state.runtime)


def _run_managed_sqlite_statement(managed: ManagedSqliteConnection, sql: str, args: Mapping[str, Any], statement_kind: str) -> DbQueryResultData:
    sql_exec, ordered = _prepare_named_args(sql, args, "?")
    with managed.lock:
        cur = managed.connection.execute(sql_exec, ordered)
        if statement_kind == "execute" or cur.description is None:
            managed.connection.commit()
            return DbQueryResultData(row=None, rows=(), row_count=cur.rowcount)
        if statement_kind == "query_many":
            sqlite_rows = cur.fetchall()
        else:
            row = cur.fetchone()
            sqlite_rows = [row] if row is not None else []
        dict_rows = tuple(dict(row) for row in sqlite_rows if row is not None)
        return DbQueryResultData(row=dict_rows[0] if dict_rows else None, rows=dict_rows, row_count=len(dict_rows))

def _resolve_dsn(spec: DbStepSpec, runtime: Mapping[str, Any]) -> str:
    database_runtime = runtime.get("database") if isinstance(runtime.get("database"), Mapping) else {}
    by_connection = {}
    if isinstance(database_runtime, Mapping):
        maybe_connections = database_runtime.get("connections")
        if isinstance(maybe_connections, Mapping):
            by_connection = maybe_connections.get(spec.connection or "") if spec.connection else {}
    configs = [item for item in (by_connection, database_runtime, {}) if isinstance(item, Mapping)]
    dsn_env = spec.dsn_env or next((str(config.get("dsnEnv")) for config in configs if config.get("dsnEnv")), None) or "AE_DATABASE_URL"
    dsn = os.environ.get(dsn_env) or spec.dsn or next((str(config.get("dsn")) for config in configs if config.get("dsn")), None)
    if not dsn:
        raise ArazzoExecutionError(f"DB step requires {dsn_env} environment variable or x-ae-db.dsn")
    return str(dsn)


def _run_db_statement(dsn: str, sql: str, args: Mapping[str, Any], statement_kind: str) -> DbQueryResultData:
    if dsn.startswith(("postgres://", "postgresql://")):
        sql_exec, ordered = _prepare_named_args(sql, args, "%s")
        try:
            import psycopg  # type: ignore
        except Exception as exc:  # pragma: no cover
            raise ArazzoExecutionError("Postgres DB steps require psycopg. Install arazzo-exec[db] or [all].") from exc
        with psycopg.connect(dsn) as conn:
            with conn.cursor() as cur:
                cur.execute(sql_exec, ordered)
                if statement_kind == "execute" or cur.description is None:
                    conn.commit()
                    return DbQueryResultData(row=None, rows=(), row_count=cur.rowcount)
                if statement_kind == "query_many":
                    rows = cur.fetchall()
                else:
                    row = cur.fetchone()
                    rows = [row] if row is not None else []
                columns = [desc.name for desc in cur.description]
    elif dsn.startswith(("mysql://", "mysql+pymysql://")):
        sql_exec, ordered = _prepare_named_args(sql, args, "%s")
        try:
            import pymysql  # type: ignore
        except Exception as exc:  # pragma: no cover
            raise ArazzoExecutionError("MySQL DB steps require pymysql. Install arazzo-exec[db] or [all].") from exc
        parsed = urlparse(dsn.replace("mysql+pymysql://", "mysql://", 1))
        conn = pymysql.connect(
            host=parsed.hostname or "localhost",
            port=parsed.port or 3306,
            user=parsed.username or "root",
            password=parsed.password or "",
            database=parsed.path.lstrip("/") or None,
            charset="utf8mb4",
            autocommit=True,
        )
        try:
            with conn.cursor() as cur:
                cur.execute(sql_exec, ordered)
                if statement_kind == "execute" or cur.description is None:
                    return DbQueryResultData(row=None, rows=(), row_count=cur.rowcount)
                if statement_kind == "query_many":
                    rows = cur.fetchall()
                else:
                    row = cur.fetchone()
                    rows = [row] if row is not None else []
                columns = [desc[0] for desc in cur.description]
        finally:
            conn.close()
    elif dsn.startswith("sqlite://"):
        sql_exec, ordered = _prepare_named_args(sql, args, "?")
        database = _sqlite_database_path(dsn)
        conn = sqlite3.connect(database)
        conn.row_factory = sqlite3.Row
        try:
            cur = conn.execute(sql_exec, ordered)
            if statement_kind == "execute" or cur.description is None:
                conn.commit()
                return DbQueryResultData(row=None, rows=(), row_count=cur.rowcount)
            if statement_kind == "query_many":
                sqlite_rows = cur.fetchall()
            else:
                row = cur.fetchone()
                sqlite_rows = [row] if row is not None else []
            dict_rows = tuple(dict(row) for row in sqlite_rows if row is not None)
            return DbQueryResultData(row=dict_rows[0] if dict_rows else None, rows=dict_rows, row_count=len(dict_rows))
        finally:
            conn.close()
    else:
        raise ArazzoExecutionError(f"Unsupported database DSN: {dsn}")
    dict_rows = tuple(dict(zip(columns, row)) for row in rows if row is not None)
    return DbQueryResultData(row=dict_rows[0] if dict_rows else None, rows=dict_rows, row_count=len(dict_rows))


def statement_from_spec(spec: DbStepSpec) -> str | None:
    return spec.query_one or spec.query_many or spec.execute or spec.sql


def _prepare_named_args(sql: str, args: Mapping[str, Any], placeholder: str) -> tuple[str, list[Any]]:
    ordered: list[Any] = []

    def replace_match(match: re.Match[str]) -> str:
        name = match.group(1)
        if name not in args:
            raise ArazzoExecutionError(f"Missing SQL argument: {name}")
        ordered.append(args[name])
        return placeholder

    return re.sub(r":([a-zA-Z_][a-zA-Z0-9_]*)", replace_match, sql), ordered


def _sqlite_database_path(dsn: str) -> str:
    if dsn == "sqlite:///:memory:":
        return ":memory:"
    if dsn.startswith("sqlite:///"):
        return dsn[len("sqlite:///") - 1:]
    raise ArazzoExecutionError(f"Unsupported SQLite DSN: {dsn}")
