from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Mapping


@dataclass(frozen=True, slots=True)
class OpenApiHttpOperationMetadata:
    method: str
    path: str
    operation_id: str | None = None
    base_url: str | None = None
    servers: tuple[str, ...] = ()
    parameters: tuple[Mapping[str, Any], ...] = ()
    request_body: Mapping[str, Any] | None = None
    responses: Mapping[str, Any] = field(default_factory=dict)
    security: object | None = None


@dataclass(frozen=True, slots=True)
class AsyncApiOperationMetadata:
    action: str | None = None
    operation_id: str | None = None
    channel_key: str | None = None
    channel_address: str | None = None
    protocols: tuple[str, ...] = ()
    servers: tuple[str, ...] = ()
    messages: tuple[Mapping[str, Any], ...] = ()
    bindings: Mapping[str, Any] = field(default_factory=dict)
    channel: Mapping[str, Any] | None = None
