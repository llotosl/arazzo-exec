from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class ExtensionManifest:
    name: str
    version: str
    keys: tuple[str, ...]
    package_extra: str | None
    description: str
