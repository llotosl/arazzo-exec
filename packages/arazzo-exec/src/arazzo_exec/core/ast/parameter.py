from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Mapping

from .base import ExtensionBag, SourceLocation, extract_extensions


@dataclass(frozen=True, slots=True)
class Parameter:
    name: str
    location: str | None = None
    value: Any = None
    raw: Mapping[str, Any] = field(default_factory=dict)
    extensions: ExtensionBag = field(default_factory=ExtensionBag)
    location_info: SourceLocation | None = None

    @classmethod
    def from_raw(cls, raw: Mapping[str, Any], *, location: SourceLocation | None = None) -> "Parameter":
        return cls(
            name=str(raw.get("name", "")),
            location=str(raw.get("in")) if raw.get("in") is not None else None,
            value=raw.get("value"),
            raw=dict(raw),
            extensions=ExtensionBag(extract_extensions(raw)),
            location_info=location,
        )


@dataclass(frozen=True, slots=True)
class RequestBody:
    payload: Any = None
    content_type: str | None = None
    raw: Mapping[str, Any] = field(default_factory=dict)
    extensions: ExtensionBag = field(default_factory=ExtensionBag)
    location: SourceLocation | None = None

    @classmethod
    def from_raw(cls, raw: Mapping[str, Any] | None, *, location: SourceLocation | None = None) -> "RequestBody | None":
        if not isinstance(raw, Mapping):
            return None
        return cls(
            payload=raw.get("payload"),
            content_type=str(raw.get("contentType")) if raw.get("contentType") is not None else None,
            raw=dict(raw),
            extensions=ExtensionBag(extract_extensions(raw)),
            location=location,
        )
