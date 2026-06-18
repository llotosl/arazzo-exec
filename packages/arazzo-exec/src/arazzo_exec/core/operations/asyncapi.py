from __future__ import annotations

from typing import Any

from arazzo_exec.core.errors import ArazzoExecutionError

from .abc import OperationResolveRequest, OperationResolver
from .loading import load_source_document
from .metadata import AsyncApiOperationMetadata
from .reference import OperationReferenceKind, json_pointer_tokens, resolve_json_pointer
from .resolved import ResolvedOperation


class AsyncApiOperationResolver(OperationResolver):
    async def resolve(self, request: OperationResolveRequest) -> ResolvedOperation:
        loaded = await load_source_document(request)
        document = loaded.document
        reference = request.reference
        operation_key: str | None
        operation: dict[str, Any]
        channel_key: str | None
        channel: dict[str, Any] | None
        kind = "asyncapi.operation"
        if reference.kind == OperationReferenceKind.OPERATION_ID:
            operation_key = reference.value
            operation = _operation_by_name(document, operation_key)
            channel_key = _operation_channel_name(operation)
            channel = _channel(document, channel_key)
        elif reference.kind == OperationReferenceKind.OPERATION_PATH:
            if reference.pointer is None:
                raise ArazzoExecutionError(f"operationPath reference does not contain a JSON pointer: {reference.raw_value}")
            operation_key, operation, channel_key, channel, kind = _operation_by_pointer(document, reference.pointer)
        elif reference.kind == OperationReferenceKind.CHANNEL_PATH:
            operation_key = None
            operation = {}
            if reference.pointer is not None:
                channel_key, channel = _channel_by_pointer(document, reference.pointer)
            else:
                channel_key = reference.value
                channel = _channel(document, channel_key)
            kind = "asyncapi.channel"
        else:  # pragma: no cover - exhaustive guard.
            raise ArazzoExecutionError(f"AsyncAPI resolver does not support {reference.kind.value}")
        metadata = AsyncApiOperationMetadata(
            action=_operation_action(operation),
            operation_id=operation_key,
            channel_key=channel_key,
            channel_address=_channel_address(channel, fallback=channel_key) if channel_key is not None else None,
            protocols=_protocols(document, channel),
            servers=_server_names(document, operation, channel),
            messages=_messages(document, operation, channel),
            bindings=_bindings(operation, channel),
            channel=channel,
        )
        return ResolvedOperation(
            resolver_name="core.asyncapi.operation",
            source_name=loaded.source.name,
            source_type="asyncapi",
            source_url=loaded.source.url,
            reference=reference,
            kind=kind,
            operation_key=operation_key,
            raw_operation=operation,
            raw_source_document=document,
            metadata=metadata,
            extensions={key: value for key, value in operation.items() if isinstance(key, str) and key.startswith("x-")},
        )


def _operation_by_name(document: dict[str, Any], operation_name: str) -> dict[str, Any]:
    operation = document.get("operations", {}).get(operation_name)
    if not isinstance(operation, dict):
        raise ArazzoExecutionError(f"AsyncAPI operation not found: {operation_name}")
    return operation


def _operation_by_pointer(document: dict[str, Any], pointer: str) -> tuple[str | None, dict[str, Any], str, dict[str, Any], str]:
    tokens = json_pointer_tokens(pointer)
    if len(tokens) >= 2 and tokens[0] == "operations":
        operation_name = tokens[1]
        operation = resolve_json_pointer(document, pointer)
        if not isinstance(operation, dict):
            raise ArazzoExecutionError(f"AsyncAPI operationPath does not point to an operation object: {pointer}")
        channel_key = _operation_channel_name(operation)
        channel = _channel(document, channel_key)
        return operation_name, operation, channel_key, channel, "asyncapi.operation"
    if len(tokens) >= 2 and tokens[0] == "channels":
        channel_key = tokens[1]
        channel = resolve_json_pointer(document, pointer)
        if not isinstance(channel, dict):
            raise ArazzoExecutionError(f"AsyncAPI operationPath does not point to a channel object: {pointer}")
        return None, {}, channel_key, channel, "asyncapi.channel"
    raise ArazzoExecutionError(f"AsyncAPI operationPath must point to #/operations/<name> or #/channels/<name>: {pointer}")


def _channel_by_pointer(document: dict[str, Any], pointer: str) -> tuple[str, dict[str, Any]]:
    tokens = json_pointer_tokens(pointer)
    if len(tokens) < 2 or tokens[0] != "channels":
        raise ArazzoExecutionError(f"AsyncAPI channelPath must point to #/channels/<name>: {pointer}")
    channel_key = tokens[1]
    channel = resolve_json_pointer(document, pointer)
    if not isinstance(channel, dict):
        raise ArazzoExecutionError(f"AsyncAPI channelPath does not point to a channel object: {pointer}")
    return channel_key, channel


def _operation_channel_name(operation: dict[str, Any]) -> str:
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


def _channel(document: dict[str, Any], channel_key: str) -> dict[str, Any]:
    channel = document.get("channels", {}).get(channel_key)
    if not isinstance(channel, dict):
        raise ArazzoExecutionError(f"AsyncAPI channel not found: {channel_key}")
    return channel


def _channel_address(channel: dict[str, Any] | None, *, fallback: str) -> str:
    if channel is None:
        return fallback
    address = channel.get("address")
    if address is None:
        return fallback
    return str(address)


def _operation_action(operation: dict[str, Any]) -> str | None:
    action = operation.get("action")
    return str(action) if action is not None else None


def _protocols(document: dict[str, Any], channel: dict[str, Any] | None) -> tuple[str, ...]:
    result: list[str] = []
    server_names: list[str] = []
    if channel is not None:
        servers = channel.get("servers")
        if isinstance(servers, list):
            server_names.extend(str(item) for item in servers)
        elif isinstance(servers, dict):
            server_names.extend(str(item) for item in servers)
    if not server_names:
        server_names.extend(str(name) for name in (document.get("servers") or {}).keys())
    for name in server_names:
        server = (document.get("servers") or {}).get(name)
        if isinstance(server, dict) and isinstance(server.get("protocol"), str):
            result.append(str(server["protocol"]))
    bindings = channel.get("bindings") if isinstance(channel, dict) else None
    if isinstance(bindings, dict):
        result.extend(str(key) for key in bindings.keys())
    return tuple(dict.fromkeys(result))


def _server_names(document: dict[str, Any], operation: dict[str, Any], channel: dict[str, Any] | None) -> tuple[str, ...]:
    result: list[str] = []
    for candidate in (operation.get("servers"), channel.get("servers") if isinstance(channel, dict) else None):
        if isinstance(candidate, list):
            result.extend(str(item) for item in candidate)
        elif isinstance(candidate, dict):
            result.extend(str(item) for item in candidate)
    if not result:
        result.extend(str(name) for name in (document.get("servers") or {}).keys())
    return tuple(dict.fromkeys(result))


def _messages(document: dict[str, Any], operation: dict[str, Any], channel: dict[str, Any] | None) -> tuple[dict[str, Any], ...]:
    candidates: list[Any] = []
    if isinstance(operation.get("messages"), list):
        candidates.extend(operation["messages"])
    if channel is not None:
        messages = channel.get("messages")
        if isinstance(messages, dict):
            candidates.extend(messages.values())
        elif isinstance(messages, list):
            candidates.extend(messages)
    resolved: list[dict[str, Any]] = []
    for candidate in candidates:
        if isinstance(candidate, dict) and isinstance(candidate.get("$ref"), str):
            ref = candidate["$ref"]
            if ref.startswith("#/"):
                value = resolve_json_pointer(document, ref)
                if isinstance(value, dict):
                    resolved.append(value)
            continue
        if isinstance(candidate, dict):
            resolved.append(candidate)
    return tuple(resolved)


def _bindings(operation: dict[str, Any], channel: dict[str, Any] | None) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for bindings in (channel.get("bindings") if isinstance(channel, dict) else None, operation.get("bindings")):
        if isinstance(bindings, dict):
            result.update(bindings)
    return result
