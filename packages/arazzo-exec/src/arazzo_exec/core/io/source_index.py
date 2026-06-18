from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING

from arazzo_exec.core.ast import ArazzoDocument, SourceDescription
from arazzo_exec.core.errors import ArazzoExecutionError
from arazzo_exec.core.security import source_policy_error

from .source_loader import LoadedSourceDocument

if TYPE_CHECKING:  # pragma: no cover
    from arazzo_exec.core.execution import RuntimeServices


@dataclass(slots=True)
class SourceIndex:
    _items: dict[str, LoadedSourceDocument] = field(default_factory=dict)

    def add(self, loaded: LoadedSourceDocument) -> None:
        self._items[loaded.source.name] = loaded

    def has(self, name: str) -> bool:
        return name in self._items

    def contains(self, name: str) -> bool:
        return self.has(name)

    def get(self, name: str) -> LoadedSourceDocument:
        return self._items[name]

    async def load(
        self,
        source: SourceDescription,
        *,
        document: ArazzoDocument,
        services: "RuntimeServices",
    ) -> LoadedSourceDocument:
        if self.contains(source.name):
            return self.get(source.name)
        policy_error = source_policy_error(source.url, services.security_policy)
        if policy_error is not None:
            raise ArazzoExecutionError(f"Security policy denied source URL {source.url!r}: {policy_error}")
        base_path = document.path.parent if document.path else Path.cwd()
        loaded = await services.source_loader.load(source, base_path=base_path)
        self.add(loaded)
        return loaded

    def as_dict(self) -> dict[str, LoadedSourceDocument]:
        return dict(self._items)

    def clear(self) -> None:
        self._items.clear()
