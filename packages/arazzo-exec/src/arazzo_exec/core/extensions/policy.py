from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum


class UnknownExtensionMode(StrEnum):
    IGNORE = "ignore"
    WARN = "warn"
    ERROR = "error"


@dataclass(frozen=True, slots=True)
class ExtensionPolicy:
    unknown_any_x: UnknownExtensionMode = UnknownExtensionMode.IGNORE
    unknown_ae_x: UnknownExtensionMode = UnknownExtensionMode.ERROR
    reserved_prefixes: tuple[str, ...] = ("x-oai-", "x-oas-", "x-arazzo")
