from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Mapping
from urllib.parse import urlparse

import httpx
import yaml

from arazzo_exec.core.ast import SourceDescription
from arazzo_exec.core.errors import ArazzoExecutionError
from arazzo_exec.core.security import SecurityPolicy, url_policy_error


@dataclass(frozen=True, slots=True)
class LoadedSourceDocument:
    source: SourceDescription
    uri: str
    document: dict[str, Any]


class SourceLoader(ABC):
    @abstractmethod
    async def load(self, source: SourceDescription, *, base_path: Path | None = None) -> LoadedSourceDocument:
        raise NotImplementedError


@dataclass
class MemorySourceLoader(SourceLoader):
    """In-memory source loader for SDK users and deterministic tests.

    Keys can be source names, exact source URLs, absolute file paths, or paths
    relative to the Arazzo document directory.
    """

    documents: Mapping[str, Mapping[str, Any]] = field(default_factory=dict)

    async def load(self, source: SourceDescription, *, base_path: Path | None = None) -> LoadedSourceDocument:
        candidates = [source.name, source.url]
        parsed = urlparse(source.url)
        if not parsed.scheme:
            path = Path(source.url)
            if not path.is_absolute() and base_path is not None:
                path = base_path / path
            candidates.append(str(path.resolve()))
            candidates.append(str(path))
        for key in candidates:
            document = self.documents.get(key)
            if document is not None:
                return LoadedSourceDocument(source=source, uri=key, document=dict(document))
        raise ArazzoExecutionError(f"No in-memory source document registered for source {source.name!r} ({source.url})")


@dataclass(frozen=True, slots=True)
class DefaultSourceLoader(SourceLoader):
    policy: SecurityPolicy = SecurityPolicy()
    timeout_seconds: float = 30.0

    def with_policy(self, policy: SecurityPolicy) -> "DefaultSourceLoader":
        return DefaultSourceLoader(policy=policy, timeout_seconds=self.timeout_seconds)

    async def load(self, source: SourceDescription, *, base_path: Path | None = None) -> LoadedSourceDocument:
        parsed = urlparse(source.url)
        if parsed.scheme in {"http", "https"}:
            if not self.policy.allow_remote_sources:
                raise ArazzoExecutionError(f"Remote source loading is disabled by security policy: {source.url}")
            error = url_policy_error(source.url, self.policy, method="GET")
            if error is not None:
                raise ArazzoExecutionError(f"Security policy denied source URL {source.url!r}: {error}")
            async with httpx.AsyncClient(timeout=self.timeout_seconds) as client:
                response = await client.get(source.url)
                response.raise_for_status()
                if self.policy.max_response_bytes is not None and len(response.content) > self.policy.max_response_bytes:
                    raise ArazzoExecutionError(
                        f"Source response exceeds security.maxResponseBytes: {len(response.content)} > {self.policy.max_response_bytes}"
                    )
                data = yaml.safe_load(response.text) or {}
                if not isinstance(data, dict):
                    raise ArazzoExecutionError(f"Source document is not an object: {source.url}")
                return LoadedSourceDocument(source=source, uri=source.url, document=data)
        if not self.policy.allow_file_sources:
            raise ArazzoExecutionError(f"File source loading is disabled by security policy: {source.url}")
        path = Path(source.url)
        if not path.is_absolute() and base_path is not None:
            path = base_path / path
        path = path.resolve()
        data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        if not isinstance(data, dict):
            raise ArazzoExecutionError(f"Source document is not an object: {path}")
        return LoadedSourceDocument(source=source, uri=str(path), document=data)
