from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Mapping

from arazzo_exec.core.errors import ArazzoExecutionError
from arazzo_exec.core.execution.resources import ResourceContext, RuntimeResource


@dataclass(slots=True)
class ManagedContainer:
    kind: str
    name: str
    container: Any

    def stop(self) -> None:
        stop = getattr(self.container, "stop", None)
        if callable(stop):
            stop()


@dataclass(slots=True)
class TestcontainersResource(RuntimeResource):
    """Starts optional Testcontainers resources declared in runtime config.

    Runtime shape::

        {
          "testcontainers": {
            "postgres": {
              "billing": {"image": "postgres:16-alpine", "database": "app"}
            },
            "mysql": {
              "billing": {"image": "mysql:8"}
            },
            "redpanda": {
              "default": {"image": "docker.redpanda.com/redpandadata/redpanda:latest"}
            }
          }
        }

    Started containers are exposed through ResourceStore keys:

    - ``container.<kind>.<name>``
    - ``db.dsn.<name>`` for Postgres/MySQL
    - ``kafka.bootstrapServers.<name>`` for Redpanda
    """

    _started: list[ManagedContainer] = field(default_factory=list)
    _keys: list[str] = field(default_factory=list)

    @property
    def name(self) -> str:
        return "testcontainers.runtime"

    def should_start(self, context: ResourceContext) -> bool:
        return bool(_containers_runtime(context.runtime))

    async def start(self, context: ResourceContext) -> None:
        runtime = _containers_runtime(context.runtime)
        for kind in ("postgres", "mysql", "redpanda"):
            raw_group = runtime.get(kind)
            if not isinstance(raw_group, Mapping):
                continue
            for raw_name, raw_config in raw_group.items():
                if not isinstance(raw_config, Mapping):
                    continue
                await self._start_one(context, kind=kind, name=str(raw_name), config=raw_config)

    async def stop(self, context: ResourceContext) -> None:
        for key in reversed(self._keys):
            context.resources.remove(key)
        self._keys.clear()
        for managed in reversed(self._started):
            managed.stop()
        self._started.clear()

    async def _start_one(self, context: ResourceContext, *, kind: str, name: str, config: Mapping[str, Any]) -> None:
        if kind == "postgres":
            container = _start_postgres(config)
            dsn = _postgres_dsn(container)
            self._store_container(context, kind, name, container)
            self._store_value(context, f"db.dsn.{name}", dsn)
            return
        if kind == "mysql":
            container = _start_mysql(config)
            dsn = _mysql_dsn(container)
            self._store_container(context, kind, name, container)
            self._store_value(context, f"db.dsn.{name}", dsn)
            return
        if kind == "redpanda":
            container = _start_redpanda(config)
            bootstrap = _redpanda_bootstrap_servers(container)
            self._store_container(context, kind, name, container)
            self._store_value(context, f"kafka.bootstrapServers.{name}", bootstrap)
            return
        raise ArazzoExecutionError(f"Unsupported testcontainers kind: {kind}")

    def _store_container(self, context: ResourceContext, kind: str, name: str, container: Any) -> None:
        self._started.append(ManagedContainer(kind=kind, name=name, container=container))
        self._store_value(context, f"container.{kind}.{name}", container)

    def _store_value(self, context: ResourceContext, key: str, value: Any) -> None:
        context.resources.set(key, value)
        self._keys.append(key)


def _containers_runtime(runtime: Mapping[str, Any]) -> Mapping[str, Any]:
    value = runtime.get("testcontainers") or runtime.get("containers")
    return value if isinstance(value, Mapping) else {}


def _start_postgres(config: Mapping[str, Any]) -> Any:
    try:
        from testcontainers.postgres import PostgresContainer  # type: ignore
    except Exception as exc:  # pragma: no cover - optional dependency boundary.
        raise ArazzoExecutionError("Postgres testcontainers require arazzo-exec[containers] or [all].") from exc
    image = str(config.get("image") or "postgres:16-alpine")
    container = PostgresContainer(image)
    _call_optional(container, "with_database", config.get("database") or config.get("dbname"))
    _call_optional(container, "with_username", config.get("username") or config.get("user"))
    _call_optional(container, "with_password", config.get("password"))
    return _started(container)


def _start_mysql(config: Mapping[str, Any]) -> Any:
    try:
        from testcontainers.mysql import MySqlContainer  # type: ignore
    except Exception as exc:  # pragma: no cover - optional dependency boundary.
        raise ArazzoExecutionError("MySQL testcontainers require arazzo-exec[containers] or [all].") from exc
    image = str(config.get("image") or "mysql:8")
    container = MySqlContainer(image)
    _call_optional(container, "with_database", config.get("database") or config.get("dbname"))
    _call_optional(container, "with_username", config.get("username") or config.get("user"))
    _call_optional(container, "with_password", config.get("password"))
    return _started(container)


def _start_redpanda(config: Mapping[str, Any]) -> Any:
    try:
        from testcontainers.redpanda import RedpandaContainer  # type: ignore
    except Exception as exc:  # pragma: no cover - optional dependency boundary.
        raise ArazzoExecutionError("Redpanda testcontainers require arazzo-exec[containers] or [all].") from exc
    image = str(config.get("image") or "docker.redpanda.com/redpandadata/redpanda:latest")
    return _started(RedpandaContainer(image))


def _started(container: Any) -> Any:
    started = container.start()
    return started if started is not None else container


def _postgres_dsn(container: Any) -> str:
    url = _connection_url(container)
    return url.replace("postgresql+psycopg2://", "postgresql://").replace("postgresql+psycopg://", "postgresql://")


def _mysql_dsn(container: Any) -> str:
    url = _connection_url(container)
    if url.startswith("mysql+mysqlconnector://"):
        return "mysql://" + url[len("mysql+mysqlconnector://") :]
    return url


def _connection_url(container: Any) -> str:
    for method_name in ("get_connection_url", "get_connection_url_for_driver"):
        method = getattr(container, method_name, None)
        if callable(method):
            try:
                value = method()
            except TypeError:
                value = method(None)
            if value:
                return str(value)
    raise ArazzoExecutionError(f"Container {container!r} does not expose a connection URL")


def _redpanda_bootstrap_servers(container: Any) -> str:
    for method_name in ("get_bootstrap_server", "get_bootstrap_servers", "get_bootstrap_servers_url"):
        method = getattr(container, method_name, None)
        if callable(method):
            value = method()
            if value:
                return str(value)
    raise ArazzoExecutionError(f"Redpanda container {container!r} does not expose bootstrap servers")


def _call_optional(container: Any, method_name: str, value: Any) -> None:
    if value is None:
        return
    method = getattr(container, method_name, None)
    if callable(method):
        method(str(value))


__all__ = ["ManagedContainer", "TestcontainersResource"]
