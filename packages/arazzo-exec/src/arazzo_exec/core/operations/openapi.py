from __future__ import annotations

from typing import Any

from arazzo_exec.core.errors import ArazzoExecutionError

from .abc import OperationResolveRequest, OperationResolver
from .loading import load_source_document
from .metadata import OpenApiHttpOperationMetadata
from .reference import OperationReferenceKind, json_pointer_tokens, resolve_json_pointer
from .resolved import ResolvedOperation


class OpenApiOperationResolver(OperationResolver):
    async def resolve(self, request: OperationResolveRequest) -> ResolvedOperation:
        loaded = await load_source_document(request)
        document = loaded.document
        reference = request.reference
        if reference.kind == OperationReferenceKind.OPERATION_ID:
            method, path, operation = _find_operation_by_id(document, reference.value)
            operation_key = reference.value
        elif reference.kind == OperationReferenceKind.OPERATION_PATH:
            if reference.pointer is None:
                raise ArazzoExecutionError(f"operationPath reference does not contain a JSON pointer: {reference.raw_value}")
            method, path, operation = _find_operation_by_pointer(document, reference.pointer)
            operation_key = operation.get("operationId") if isinstance(operation.get("operationId"), str) else f"{method} {path}"
        else:
            raise ArazzoExecutionError(f"OpenAPI resolver does not support {reference.kind.value}")
        operation_id = operation.get("operationId") if isinstance(operation.get("operationId"), str) else None
        metadata = OpenApiHttpOperationMetadata(
            method=method,
            path=path,
            operation_id=operation_id,
            base_url=_base_url(document, operation),
            servers=tuple(_server_urls(operation.get("servers")) or _server_urls(document.get("servers"))),
            parameters=tuple(item for item in operation.get("parameters", ()) if isinstance(item, dict)),
            request_body=operation.get("requestBody") if isinstance(operation.get("requestBody"), dict) else None,
            responses=operation.get("responses") if isinstance(operation.get("responses"), dict) else {},
            security=operation.get("security"),
        )
        return ResolvedOperation(
            resolver_name="core.openapi.operation",
            source_name=loaded.source.name,
            source_type="openapi",
            source_url=loaded.source.url,
            reference=reference,
            kind="openapi.http",
            operation_key=operation_key,
            raw_operation=operation,
            raw_source_document=document,
            metadata=metadata,
            extensions={key: value for key, value in operation.items() if isinstance(key, str) and key.startswith("x-")},
        )


def _find_operation_by_id(openapi: dict[str, Any], operation_id: str) -> tuple[str, str, dict[str, Any]]:
    paths = openapi.get("paths", {})
    for path, path_item in paths.items():
        if not isinstance(path_item, dict):
            continue
        for method, operation in path_item.items():
            if _is_http_method(method) and isinstance(operation, dict) and operation.get("operationId") == operation_id:
                return method.upper(), str(path), operation
    raise ArazzoExecutionError(f"OpenAPI operationId not found: {operation_id}")


def _find_operation_by_pointer(openapi: dict[str, Any], pointer: str) -> tuple[str, str, dict[str, Any]]:
    tokens = json_pointer_tokens(pointer)
    if len(tokens) != 3 or tokens[0] != "paths" or not _is_http_method(tokens[2]):
        raise ArazzoExecutionError("OpenAPI operationPath must point to an operation object like #/paths/~1invoices/post")
    operation = resolve_json_pointer(openapi, pointer)
    if not isinstance(operation, dict):
        raise ArazzoExecutionError(f"OpenAPI operationPath does not point to an operation object: {pointer}")
    return tokens[2].upper(), tokens[1], operation


def _is_http_method(method: str) -> bool:
    return method.lower() in {"get", "post", "put", "patch", "delete", "head", "options", "trace"}


def _base_url(openapi: dict[str, Any], operation: dict[str, Any]) -> str | None:
    operation_servers = operation.get("servers")
    url = _first_server_url(operation_servers)
    if url:
        return url
    return _first_server_url(openapi.get("servers"))


def _first_server_url(servers: object) -> str | None:
    urls = _server_urls(servers)
    return urls[0] if urls else None


def _server_urls(servers: object) -> tuple[str, ...]:
    if not isinstance(servers, list):
        return ()
    result: list[str] = []
    for server in servers:
        if isinstance(server, dict) and isinstance(server.get("url"), str):
            result.append(str(server["url"]))
    return tuple(result)
