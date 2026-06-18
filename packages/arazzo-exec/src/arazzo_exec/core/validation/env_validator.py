from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass

from arazzo_exec.core.ast import ArazzoDocument

from .diagnostic import Diagnostic, DiagnosticSeverity
from .validator import DocumentValidator


@dataclass(frozen=True, slots=True)
class EnvReference:
    name: str
    pointer: str
    key: str


class EnvValidator(DocumentValidator):
    def __init__(self, env: Mapping[str, str]) -> None:
        self._env = env

    def validate(self, target: object) -> Sequence[Diagnostic]:
        if not isinstance(target, ArazzoDocument):
            return []
        diagnostics: list[Diagnostic] = []
        seen: set[str] = set()
        for reference in collect_env_references(target):
            unique_key = f"{reference.name}@{reference.pointer}"
            if unique_key in seen:
                continue
            seen.add(unique_key)
            if reference.name not in self._env:
                diagnostics.append(missing_env_diagnostic(reference.name, pointer=reference.pointer))
        return diagnostics


def collect_env_references(document: ArazzoDocument | Mapping[str, object]) -> tuple[EnvReference, ...]:
    raw: object = document.raw if isinstance(document, ArazzoDocument) else document
    references: list[EnvReference] = []
    _collect_from_value(raw, pointer="", references=references)
    return tuple(references)


def missing_env_diagnostic(name: str, *, pointer: str = "") -> Diagnostic:
    return Diagnostic(code="AE040", severity=DiagnosticSeverity.ERROR, message=f"Missing required environment variable: {name}", pointer=pointer)


def _collect_from_value(value: object, *, pointer: str, references: list[EnvReference]) -> None:
    if isinstance(value, Mapping):
        for raw_key, item in value.items():
            key = str(raw_key)
            child_pointer = f"{pointer}/{_escape_pointer(key)}"
            if key.endswith("Env"):
                _collect_env_leaf(item, pointer=child_pointer, key=key, references=references)
            _collect_from_value(item, pointer=child_pointer, references=references)
        return
    if isinstance(value, list):
        for index, item in enumerate(value):
            _collect_from_value(item, pointer=f"{pointer}/{index}", references=references)


def _collect_env_leaf(value: object, *, pointer: str, key: str, references: list[EnvReference]) -> None:
    if isinstance(value, str) and value:
        references.append(EnvReference(name=value, pointer=pointer, key=key))
        return
    if isinstance(value, Mapping):
        for raw_child_key, child_value in value.items():
            child_pointer = f"{pointer}/{_escape_pointer(str(raw_child_key))}"
            if isinstance(child_value, str) and child_value:
                references.append(EnvReference(name=child_value, pointer=child_pointer, key=key))
            elif isinstance(child_value, list):
                for index, item in enumerate(child_value):
                    if isinstance(item, str) and item:
                        references.append(EnvReference(name=item, pointer=f"{child_pointer}/{index}", key=key))
        return
    if isinstance(value, list):
        for index, item in enumerate(value):
            if isinstance(item, str) and item:
                references.append(EnvReference(name=item, pointer=f"{pointer}/{index}", key=key))


def _escape_pointer(value: str) -> str:
    return value.replace("~", "~0").replace("/", "~1")
