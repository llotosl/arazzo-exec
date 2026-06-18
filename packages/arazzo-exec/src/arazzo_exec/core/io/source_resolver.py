from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from arazzo_exec.core.ast import ArazzoDocument, Step
from arazzo_exec.core.errors import ArazzoExecutionError
from arazzo_exec.core.security import SecurityPolicy, source_policy_error

from .source_index import SourceIndex
from .source_loader import DefaultSourceLoader, LoadedSourceDocument, SourceLoader


@dataclass(frozen=True, slots=True)
class ResolvedOperation:
    source_name: str
    source_type: str
    operation_name: str | None
    operation: dict[str, Any]
    method: str | None = None
    path: str | None = None
    base_url: str | None = None
    channel_path: str | None = None
    channel_address: str | None = None
    channel: dict[str, Any] | None = None


@dataclass(slots=True)
class SourceResolver:
    document: ArazzoDocument
    loader: SourceLoader = field(default_factory=DefaultSourceLoader)
    index: SourceIndex = field(default_factory=SourceIndex)
    security_policy: SecurityPolicy = field(default_factory=SecurityPolicy)

    async def load_all(self) -> SourceIndex:
        for source in self.document.source_descriptions:
            if not self.index.contains(source.name):
                self.index.add(await self._load_source(source.name))
        return self.index

    async def load_source(self, source_name: str) -> LoadedSourceDocument:
        if not self.index.contains(source_name):
            self.index.add(await self._load_source(source_name))
        return self.index.get(source_name)

    async def _load_source(self, source_name: str) -> LoadedSourceDocument:
        source = self.document.source_by_name(source_name)
        policy_error = source_policy_error(source.url, self.security_policy)
        if policy_error is not None:
            raise ArazzoExecutionError(f"Security policy denied source URL {source.url!r}: {policy_error}")
        base_path = self.document.path.parent if self.document.path else Path.cwd()
        return await self.loader.load(source, base_path=base_path)

    async def resolve_step_operation(self, step: Step) -> ResolvedOperation:
        if step.operation_id:
            source_name, operation_name = _resolve_source_operation(step.operation_id)
            loaded = await self.load_source(source_name)
            if loaded.source.type == "openapi":
                method, path, operation = _find_openapi_operation_by_id(loaded.document, operation_name)
                return ResolvedOperation(
                    source_name=source_name,
                    source_type="openapi",
                    operation_name=operation_name,
                    operation=operation,
                    method=method,
                    path=path,
                    base_url=_openapi_base_url(loaded.document, operation),
                )
            if loaded.source.type == "asyncapi":
                operation = loaded.document.get("operations", {}).get(operation_name)
                if not isinstance(operation, dict):
                    raise ArazzoExecutionError(f"AsyncAPI operation not found: {operation_name}")
                channel_name = _asyncapi_operation_channel_name(operation)
                channel = _asyncapi_channel(loaded.document, channel_name)
                return ResolvedOperation(
                    source_name=source_name,
                    source_type="asyncapi",
                    operation_name=operation_name,
                    operation=operation,
                    channel_path=channel_name,
                    channel_address=_asyncapi_channel_address(channel, fallback=channel_name),
                    channel=channel,
                )
            raise ArazzoExecutionError(f"Unsupported source type: {loaded.source.type}")
        if step.operation_path:
            source_name, pointer = _resolve_source_pointer(step.operation_path, self.document, step=step)
            loaded = await self.load_source(source_name)
            if loaded.source.type == "openapi":
                method, path, operation = _find_openapi_operation_by_pointer(loaded.document, pointer)
                return ResolvedOperation(
                    source_name=source_name,
                    source_type="openapi",
                    operation_name=operation.get("operationId") if isinstance(operation.get("operationId"), str) else None,
                    operation=operation,
                    method=method,
                    path=path,
                    base_url=_openapi_base_url(loaded.document, operation),
                )
            if loaded.source.type == "asyncapi":
                operation_name, operation, channel_name, channel = _find_asyncapi_operation_by_pointer(loaded.document, pointer)
                return ResolvedOperation(
                    source_name=source_name,
                    source_type="asyncapi",
                    operation_name=operation_name,
                    operation=operation,
                    channel_path=channel_name,
                    channel_address=_asyncapi_channel_address(channel, fallback=channel_name),
                    channel=channel,
                )
            raise ArazzoExecutionError(f"Unsupported source type for operationPath: {loaded.source.type!r}")
        if step.channel_path:
            source_name, channel_name = _resolve_source_operation(step.channel_path)
            loaded = await self.load_source(source_name)
            channel = _asyncapi_channel(loaded.document, channel_name) if loaded.source.type == "asyncapi" else None
            return ResolvedOperation(
                source_name=source_name,
                source_type=loaded.source.type,
                operation_name=None,
                operation={},
                channel_path=channel_name,
                channel_address=_asyncapi_channel_address(channel, fallback=channel_name) if channel is not None else channel_name,
                channel=channel,
            )
        raise ArazzoExecutionError(f"Step does not reference a source operation: {step.step_id}")


def _resolve_source_operation(ref: str) -> tuple[str, str]:
    if not ref.startswith("$sourceDescriptions."):
        raise ArazzoExecutionError(f"Only sourceDescription refs are supported by the default resolver: {ref}")
    rest = ref[len("$sourceDescriptions."):]
    source_name, _, operation_name = rest.partition(".")
    if not source_name or not operation_name:
        raise ArazzoExecutionError(f"Invalid sourceDescription ref: {ref}")
    return source_name, operation_name


def _resolve_source_pointer(ref: str, document: ArazzoDocument, *, step: Step | None = None) -> tuple[str, str]:
    if ref.startswith("$sourceDescriptions."):
        rest = ref[len("$sourceDescriptions."):]
        if "#" in rest:
            source_name, pointer = rest.split("#", 1)
            source_name = source_name.rstrip(".")
            if not source_name:
                raise ArazzoExecutionError(f"Invalid operationPath sourceDescription ref: {ref}")
            return source_name, _normalize_json_pointer("#" + pointer)
        source_name, _, pointer = rest.partition(".")
        if source_name and pointer.startswith("#/"):
            return source_name, _normalize_json_pointer(pointer)
        raise ArazzoExecutionError(f"Invalid operationPath sourceDescription ref: {ref}")
    if ref.startswith(("#/", "/")):
        configured_source = step.extensions.get("x-ae-source") if step is not None else None
        if isinstance(configured_source, str) and configured_source:
            return configured_source, _normalize_json_pointer(ref)
        if len(document.source_descriptions) != 1:
            raise ArazzoExecutionError("Bare operationPath JSON pointers require exactly one sourceDescription or x-ae-source")
        return document.source_descriptions[0].name, _normalize_json_pointer(ref)
    if "#" in ref:
        source_name, pointer = ref.split("#", 1)
        if not source_name:
            raise ArazzoExecutionError(f"Invalid operationPath source ref: {ref}")
        return source_name, _normalize_json_pointer("#" + pointer)
    raise ArazzoExecutionError(f"Unsupported operationPath format: {ref}")


def resolve_json_pointer(document: Any, pointer: str) -> Any:
    current = document
    for token in _json_pointer_tokens(pointer):
        if isinstance(current, dict):
            if token not in current:
                raise ArazzoExecutionError(f"JSON pointer token not found: {token!r} in {pointer!r}")
            current = current[token]
            continue
        if isinstance(current, list):
            try:
                index = int(token)
            except ValueError as exc:
                raise ArazzoExecutionError(f"JSON pointer list token is not an integer: {token!r}") from exc
            try:
                current = current[index]
            except IndexError as exc:
                raise ArazzoExecutionError(f"JSON pointer list index out of range: {index}") from exc
            continue
        raise ArazzoExecutionError(f"JSON pointer cannot descend into {type(current).__name__}: {pointer}")
    return current


def _find_openapi_operation_by_id(openapi: dict[str, Any], operation_id: str) -> tuple[str, str, dict[str, Any]]:
    paths = openapi.get("paths", {})
    for path, path_item in paths.items():
        if not isinstance(path_item, dict):
            continue
        for method, operation in path_item.items():
            if _is_http_method(method) and isinstance(operation, dict) and operation.get("operationId") == operation_id:
                return method.upper(), str(path), operation
    raise ArazzoExecutionError(f"OpenAPI operationId not found: {operation_id}")


def _find_openapi_operation_by_pointer(openapi: dict[str, Any], pointer: str) -> tuple[str, str, dict[str, Any]]:
    tokens = _json_pointer_tokens(pointer)
    if len(tokens) != 3 or tokens[0] != "paths" or not _is_http_method(tokens[2]):
        raise ArazzoExecutionError("OpenAPI operationPath must point to an operation object like #/paths/~1invoices/post")
    operation = resolve_json_pointer(openapi, pointer)
    if not isinstance(operation, dict):
        raise ArazzoExecutionError(f"OpenAPI operationPath does not point to an operation object: {pointer}")
    return tokens[2].upper(), tokens[1], operation


def _find_asyncapi_operation_by_pointer(document: dict[str, Any], pointer: str) -> tuple[str | None, dict[str, Any], str, dict[str, Any]]:
    tokens = _json_pointer_tokens(pointer)
    if len(tokens) >= 2 and tokens[0] == "operations":
        operation_name = tokens[1]
        operation = resolve_json_pointer(document, pointer)
        if not isinstance(operation, dict):
            raise ArazzoExecutionError(f"AsyncAPI operationPath does not point to an operation object: {pointer}")
        channel_name = _asyncapi_operation_channel_name(operation)
        channel = _asyncapi_channel(document, channel_name)
        return operation_name, operation, channel_name, channel
    if len(tokens) >= 2 and tokens[0] == "channels":
        channel_name = tokens[1]
        channel = resolve_json_pointer(document, pointer)
        if not isinstance(channel, dict):
            raise ArazzoExecutionError(f"AsyncAPI operationPath does not point to a channel object: {pointer}")
        return None, {}, channel_name, channel
    raise ArazzoExecutionError(f"AsyncAPI operationPath must point to #/operations/<name> or #/channels/<name>: {pointer}")


def _normalize_json_pointer(pointer: str) -> str:
    if pointer.startswith("#"):
        pointer = pointer[1:]
    if not pointer.startswith("/"):
        raise ArazzoExecutionError(f"Invalid JSON pointer: {pointer!r}")
    return "#" + pointer


def _json_pointer_tokens(pointer: str) -> list[str]:
    pointer = _normalize_json_pointer(pointer)
    if pointer == "#":
        return []
    return [token.replace("~1", "/").replace("~0", "~") for token in pointer[2:].split("/")]


def _is_http_method(method: str) -> bool:
    return method.lower() in {"get", "post", "put", "patch", "delete", "head", "options", "trace"}


def _openapi_base_url(openapi: dict[str, Any], operation: dict[str, Any]) -> str | None:
    operation_servers = operation.get("servers")
    if isinstance(operation_servers, list):
        url = _first_server_url(operation_servers)
        if url:
            return url
    return _first_server_url(openapi.get("servers"))


def _first_server_url(servers: object) -> str | None:
    if not isinstance(servers, list):
        return None
    for server in servers:
        if isinstance(server, dict) and isinstance(server.get("url"), str):
            return str(server["url"])
    return None


def _asyncapi_operation_channel_name(operation: dict[str, Any]) -> str:
    channel = operation.get("channel")
    if isinstance(channel, dict):
        ref = channel.get("$ref")
        if isinstance(ref, str) and ref.startswith("#/channels/"):
            return ref.rsplit("/", 1)[-1].replace("~1", "/").replace("~0", "~")
        if isinstance(channel.get("name"), str):
            return str(channel["name"])
    if isinstance(channel, str):
        return channel
    raise ArazzoExecutionError(f"Unsupported AsyncAPI operation channel: {operation!r}")


def _asyncapi_channel(document: dict[str, Any], channel_name: str) -> dict[str, Any]:
    channel = document.get("channels", {}).get(channel_name)
    if not isinstance(channel, dict):
        raise ArazzoExecutionError(f"AsyncAPI channel not found: {channel_name}")
    return channel


def _asyncapi_channel_address(channel: dict[str, Any] | None, *, fallback: str) -> str:
    if channel is None:
        return fallback
    address = channel.get("address")
    if address is None:
        return fallback
    return str(address)
