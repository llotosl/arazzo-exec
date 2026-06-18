from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Mapping

from .base import ExtensionBag, SourceLocation, extract_extensions


@dataclass(frozen=True, slots=True)
class SourceDescription:
    name: str
    url: str
    type: str
    raw: Mapping[str, Any] = field(default_factory=dict)
    extensions: ExtensionBag = field(default_factory=ExtensionBag)
    location: SourceLocation | None = None

    @classmethod
    def from_raw(cls, raw: Mapping[str, Any], *, location: SourceLocation | None = None) -> "SourceDescription":
        return cls(
            name=str(raw.get("name", "")),
            url=str(raw.get("url", "")),
            type=str(raw.get("type", "")),
            raw=dict(raw),
            extensions=ExtensionBag(extract_extensions(raw)),
            location=location,
        )
