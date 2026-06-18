from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from typing import Mapping, Sequence

from arazzo_exec.core.ast import ArazzoDocument, SourceDescription, Step, Workflow
from arazzo_exec.core.errors import ArazzoExecutionError


class OperationReferenceKind(StrEnum):
    OPERATION_ID = "operationId"
    OPERATION_PATH = "operationPath"
    CHANNEL_PATH = "channelPath"


@dataclass(frozen=True, slots=True)
class OperationReference:
    kind: OperationReferenceKind
    raw_value: str
    source_name: str | None
    value: str
    pointer: str | None
    step_id: str
    workflow_id: str

    @property
    def is_pointer(self) -> bool:
        return self.pointer is not None


class OperationReferenceParser:
    def parse(self, document: ArazzoDocument, workflow: Workflow, step: Step) -> OperationReference | None:
        refs = (
            (OperationReferenceKind.OPERATION_ID, step.operation_id),
            (OperationReferenceKind.OPERATION_PATH, step.operation_path),
            (OperationReferenceKind.CHANNEL_PATH, step.channel_path),
        )
        present = [(kind, value) for kind, value in refs if value is not None]
        if not present:
            return None
        if len(present) > 1:
            names = ", ".join(kind.value for kind, _value in present)
            raise ArazzoExecutionError(f"Step {step.step_id!r} has multiple operation references: {names}")

        kind, raw_value = present[0]
        raw = str(raw_value)

        if kind is OperationReferenceKind.OPERATION_ID:
            source_name, operation_name = parse_operation_id_ref(raw, document, step)
            return OperationReference(
                kind=kind,
                raw_value=raw,
                source_name=source_name,
                value=operation_name,
                pointer=None,
                step_id=step.step_id,
                workflow_id=workflow.workflow_id,
            )

        if kind is OperationReferenceKind.OPERATION_PATH:
            source_name, pointer = parse_operation_path_ref(raw, document, step)
            return OperationReference(
                kind=kind,
                raw_value=raw,
                source_name=source_name,
                value=pointer,
                pointer=pointer,
                step_id=step.step_id,
                workflow_id=workflow.workflow_id,
            )

        source_name, value = parse_channel_path_ref(raw, document, step)
        pointer = value if value.startswith("#/") else None
        return OperationReference(
            kind=kind,
            raw_value=raw,
            source_name=source_name,
            value=value,
            pointer=pointer,
            step_id=step.step_id,
            workflow_id=workflow.workflow_id,
        )


def explicit_step_source_name(step: Step | None) -> str | None:
    if step is None:
        return None
    source = step.extensions.get("x-ae-source")
    if isinstance(source, str) and source:
        return source
    if isinstance(source, Mapping) and isinstance(source.get("name"), str):
        return str(source["name"])
    return None


# Public alias used by selectors and validators.
source_override = explicit_step_source_name


def operation_resolver_override(step: Step) -> str | None:
    override = step.extensions.get("x-ae-operationResolver")
    if isinstance(override, str):
        return override
    if isinstance(override, Mapping) and isinstance(override.get("name"), str):
        return str(override["name"])
    return None


def effective_source_type(source: SourceDescription) -> str:
    configured = source.extensions.get("x-ae-source")
    if isinstance(configured, Mapping) and isinstance(configured.get("type"), str):
        return str(configured["type"])
    return source.type


def infer_source_name(document: ArazzoDocument, step: Step | None = None, *, source_type: str | None = None) -> str | None:
    configured = explicit_step_source_name(step)
    if configured:
        return configured
    sources = document.source_descriptions
    if source_type is not None:
        sources = tuple(source for source in sources if effective_source_type(source) == source_type)
    if len(sources) == 1:
        return sources[0].name
    return None


def parse_operation_id_ref(ref: str, document: ArazzoDocument, step: Step | None = None) -> tuple[str | None, str]:
    if ref.startswith("$sourceDescriptions."):
        rest = ref[len("$sourceDescriptions."):]
        source_name, separator, operation_name = rest.partition(".")
        if not source_name or not separator or not operation_name:
            raise ArazzoExecutionError(f"Invalid operationId sourceDescription reference: {ref}")
        return source_name, operation_name
    return infer_source_name(document, step), ref


def parse_operation_path_ref(ref: str, document: ArazzoDocument, step: Step | None = None) -> tuple[str | None, str]:
    if ref.startswith("$sourceDescriptions."):
        rest = ref[len("$sourceDescriptions."):]
        if "#" in rest:
            source_name, pointer = rest.split("#", 1)
            source_name = source_name.rstrip(".")
            if not source_name:
                raise ArazzoExecutionError(f"Invalid operationPath sourceDescription ref: {ref}")
            return source_name, normalize_json_pointer("#" + pointer)
        source_name, _separator, pointer = rest.partition(".")
        if source_name and pointer.startswith("#/"):
            return source_name, normalize_json_pointer(pointer)
        raise ArazzoExecutionError(f"Invalid operationPath sourceDescription ref: {ref}")
    if ref.startswith(("#/", "/")):
        return infer_source_name(document, step), normalize_json_pointer(ref)
    if "#" in ref:
        source_name, pointer = ref.split("#", 1)
        if not source_name:
            raise ArazzoExecutionError(f"Invalid operationPath source ref: {ref}")
        return source_name, normalize_json_pointer("#" + pointer)
    raise ArazzoExecutionError(f"Unsupported operationPath format: {ref}")


def parse_channel_path_ref(ref: str, document: ArazzoDocument, step: Step | None = None) -> tuple[str | None, str]:
    if ref.startswith("$sourceDescriptions."):
        rest = ref[len("$sourceDescriptions."):]
        if "#" in rest:
            source_name, pointer = rest.split("#", 1)
            source_name = source_name.rstrip(".")
            if not source_name:
                raise ArazzoExecutionError(f"Invalid channelPath sourceDescription ref: {ref}")
            return source_name, normalize_json_pointer("#" + pointer)
        source_name, separator, channel_name = rest.partition(".")
        if not source_name or not separator or not channel_name:
            raise ArazzoExecutionError(f"Invalid channelPath sourceDescription ref: {ref}")
        return source_name, channel_name
    if ref.startswith(("#/", "/")):
        return infer_source_name(document, step), normalize_json_pointer(ref)
    if "#" in ref:
        source_name, pointer = ref.split("#", 1)
        if not source_name:
            raise ArazzoExecutionError(f"Invalid channelPath source ref: {ref}")
        return source_name, normalize_json_pointer("#" + pointer)
    return infer_source_name(document, step), ref


def normalize_json_pointer(pointer: str) -> str:
    if pointer.startswith("#"):
        pointer = pointer[1:]
    if not pointer.startswith("/"):
        raise ArazzoExecutionError(f"Invalid JSON pointer: {pointer!r}")
    return "#" + pointer


def json_pointer_tokens(pointer: str) -> tuple[str, ...]:
    pointer = normalize_json_pointer(pointer)
    if pointer == "#":
        return ()
    return tuple(token.replace("~1", "/").replace("~0", "~") for token in pointer[2:].split("/"))


def resolve_json_pointer(document: object, pointer: str) -> object:
    current = document
    for token in json_pointer_tokens(pointer):
        if isinstance(current, dict):
            if token not in current:
                raise ArazzoExecutionError(f"JSON pointer token not found: {token!r} in {pointer!r}")
            current = current[token]
            continue
        if isinstance(current, list):
            try:
                index = int(token)
            except ValueError as exc:
                raise ArazzoExecutionError(f"JSON pointer list token is not an integer: {token!r}") from exc
            try:
                current = current[index]
            except IndexError as exc:
                raise ArazzoExecutionError(f"JSON pointer list index out of range: {index}") from exc
            continue
        raise ArazzoExecutionError(f"JSON pointer cannot descend into {type(current).__name__}: {pointer}")
    return current


def select_source(sources: Sequence[SourceDescription], reference: OperationReference) -> SourceDescription:
    if reference.source_name is None:
        raise ArazzoExecutionError(
            f"Source is ambiguous for reference {reference.raw_value!r}; add x-ae-source or $sourceDescriptions.<name> reference"
        )
    for source in sources:
        if source.name == reference.source_name:
            return source
    raise ArazzoExecutionError(f"Unknown sourceDescription: {reference.source_name!r}")
