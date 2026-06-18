from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Mapping

EXTENSION_PREFIX = "x-"
AE_EXTENSION_PREFIX = "x-ae-"
RESERVED_EXTENSION_PREFIXES = ("x-oai-", "x-oas-", "x-arazzo")


def extract_extensions(raw: Mapping[str, Any] | None) -> dict[str, Any]:
    if not isinstance(raw, Mapping):
        return {}
    return {
        str(key): value
        for key, value in raw.items()
        if isinstance(key, str) and key.startswith(EXTENSION_PREFIX)
    }


def is_extension_key(key: str) -> bool:
    return key.startswith(EXTENSION_PREFIX)


def is_ae_extension_key(key: str) -> bool:
    return key.startswith(AE_EXTENSION_PREFIX)


def is_reserved_extension_key(key: str) -> bool:
    return key.startswith(RESERVED_EXTENSION_PREFIXES)


@dataclass(frozen=True, slots=True)
class SourceLocation:
    uri: str | None
    pointer: str
    line: int | None = None
    column: int | None = None

    @classmethod
    def for_path(cls, path: str | Path | None, pointer: str = "") -> "SourceLocation | None":
        if path is None:
            return None
        return cls(uri=str(path), pointer=pointer or "")


@dataclass(frozen=True, slots=True)
class ExtensionBag:
    values: Mapping[str, Any] = field(default_factory=dict)

    def __contains__(self, key: str) -> bool:
        return key in self.values

    def __iter__(self):
        return iter(self.values)

    def __len__(self) -> int:
        return len(self.values)

    def get(self, key: str, default: Any = None) -> Any:
        return self.values.get(key, default)

    def require(self, key: str) -> Any:
        if key not in self.values:
            raise KeyError(key)
        return self.values[key]

    def keys(self):
        return self.values.keys()

    def items(self):
        return self.values.items()

    def to_dict(self) -> dict[str, Any]:
        return dict(self.values)


@dataclass(frozen=True, slots=True)
class ArazzoNode:
    raw: Mapping[str, Any] = field(default_factory=dict)
    extensions: ExtensionBag = field(default_factory=ExtensionBag)
    location: SourceLocation | None = None
