from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Mapping

from .base import ExtensionBag, SourceLocation, extract_extensions


@dataclass(frozen=True, slots=True)
class Criterion:
    condition: Any = None
    context: Any = None
    type: str | None = None
    raw: Mapping[str, Any] = field(default_factory=dict)
    extensions: ExtensionBag = field(default_factory=ExtensionBag)
    location: SourceLocation | None = None

    @classmethod
    def from_raw(cls, raw: Mapping[str, Any], *, location: SourceLocation | None = None) -> "Criterion":
        return cls(
            condition=raw.get("condition"),
            context=raw.get("context"),
            type=str(raw.get("type")) if raw.get("type") is not None else None,
            raw=dict(raw),
            extensions=ExtensionBag(extract_extensions(raw)),
            location=location,
        )
