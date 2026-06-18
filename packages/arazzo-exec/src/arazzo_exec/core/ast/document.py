from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Mapping

from .base import ExtensionBag, SourceLocation, extract_extensions
from .components import Components
from .source import SourceDescription
from .workflow import Workflow


@dataclass(frozen=True, slots=True)
class Info:
    title: str | None = None
    summary: str | None = None
    description: str | None = None
    version: str | None = None
    raw: Mapping[str, Any] = field(default_factory=dict)
    extensions: ExtensionBag = field(default_factory=ExtensionBag)
    location: SourceLocation | None = None

    @classmethod
    def from_raw(cls, raw: Mapping[str, Any] | None, *, location: SourceLocation | None = None) -> "Info":
        raw = raw or {}
        return cls(
            title=str(raw.get("title")) if raw.get("title") is not None else None,
            summary=str(raw.get("summary")) if raw.get("summary") is not None else None,
            description=str(raw.get("description")) if raw.get("description") is not None else None,
            version=str(raw.get("version")) if raw.get("version") is not None else None,
            raw=dict(raw),
            extensions=ExtensionBag(extract_extensions(raw)),
            location=location,
        )


@dataclass(frozen=True, slots=True)
class ArazzoDocument:
    arazzo: str
    info: Info
    source_descriptions: tuple[SourceDescription, ...]
    workflows: tuple[Workflow, ...]
    components: Components | None = None
    self_uri: str | None = None
    raw: Mapping[str, Any] = field(default_factory=dict)
    extensions: ExtensionBag = field(default_factory=ExtensionBag)
    location: SourceLocation | None = None
    path: Path | None = None

    @property
    def version(self) -> str:
        return self.arazzo

    @classmethod
    def from_raw(cls, raw: Mapping[str, Any], *, path: Path | None = None, location: SourceLocation | None = None) -> "ArazzoDocument":
        return cls(
            arazzo=str(raw.get("arazzo", "")),
            info=Info.from_raw(raw.get("info") if isinstance(raw.get("info"), Mapping) else {}),
            source_descriptions=tuple(SourceDescription.from_raw(item) for item in (raw.get("sourceDescriptions") or []) if isinstance(item, Mapping)),
            workflows=tuple(Workflow.from_raw(item) for item in (raw.get("workflows") or []) if isinstance(item, Mapping)),
            components=Components.from_raw(raw.get("components") if isinstance(raw.get("components"), Mapping) else None),
            self_uri=str(raw.get("$self")) if raw.get("$self") is not None else None,
            raw=dict(raw),
            extensions=ExtensionBag(extract_extensions(raw)),
            location=location or SourceLocation.for_path(path),
            path=path,
        )

    def workflow_by_id(self, workflow_id: str | None = None) -> Workflow:
        if workflow_id is None:
            if not self.workflows:
                raise KeyError("Arazzo document does not contain workflows")
            return self.workflows[0]
        for workflow in self.workflows:
            if workflow.workflow_id == workflow_id:
                return workflow
        raise KeyError(f"Workflow not found: {workflow_id}")

    def source_by_name(self, name: str) -> SourceDescription:
        for source in self.source_descriptions:
            if source.name == name:
                return source
        raise KeyError(f"SourceDescription not found: {name}")
