from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Mapping

from .reference import OperationReference


@dataclass(frozen=True, slots=True)
class ResolvedOperation:
    resolver_name: str
    source_name: str
    source_type: str
    source_url: str
    reference: OperationReference
    kind: str
    operation_key: str | None
    raw_operation: Any
    raw_source_document: Any
    metadata: object
    extensions: Mapping[str, Any] = field(default_factory=dict)

    def metadata_as(self, expected_type: type[object]) -> object:
        if not isinstance(self.metadata, expected_type):
            raise TypeError(f"Resolved operation metadata is {type(self.metadata).__name__}, not {expected_type.__name__}")
        return self.metadata
