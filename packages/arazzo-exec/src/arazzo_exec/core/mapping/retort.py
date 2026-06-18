from __future__ import annotations

from dataclasses import MISSING, fields, is_dataclass
from typing import Any, Mapping, TypeVar, get_args, get_origin

T = TypeVar("T")


class DataclassMapper:
    """Injectable dataclass load/dump adapter.

    When ``adaptix`` is installed, the mapper delegates construction/dumping to a
    per-instance ``Retort``. Before loading, raw extension specs are normalized to
    dataclass field names, so Arazzo-style camelCase keys such as ``queryOne`` map
    to Python fields such as ``query_one`` consistently with the fallback mapper.
    """

    def __init__(self) -> None:
        self._retort: Any | None = None
        try:  # pragma: no cover - optional dependency path
            from adaptix import Retort  # type: ignore
        except Exception:
            self._retort = None
        else:
            self._retort = Retort()

    @property
    def uses_adaptix(self) -> bool:
        return self._retort is not None

    def load(self, raw: Any, model: type[T]) -> T:
        normalized = _normalize_for_model(raw, model)
        if self._retort is not None:  # pragma: no cover - depends on optional dependency
            return self._retort.load(normalized, model)
        return _fallback_load(normalized, model)

    def dump(self, value: Any, model: type[Any] | None = None) -> Any:
        if self._retort is not None:  # pragma: no cover - depends on optional dependency
            if model is None:
                return self._retort.dump(value)
            return self._retort.dump(value, model)
        return _fallback_dump(value)


def _normalize_for_model(raw: Any, model: Any) -> Any:
    if not is_dataclass(model) or not isinstance(raw, Mapping):
        return raw
    normalized: dict[str, Any] = {}
    for field in fields(model):
        for name in _candidate_names(field.name):
            if name in raw:
                normalized[field.name] = _normalize_for_annotation(raw[name], field.type)
                break
    return normalized


def _normalize_for_annotation(value: Any, annotation: Any) -> Any:
    origin = get_origin(annotation)
    args = get_args(annotation)
    if origin in (list, tuple) and args:
        return [_normalize_for_annotation(item, args[0]) for item in value]
    if origin is dict:
        return dict(value)
    if origin in (Mapping,):
        return dict(value)
    if isinstance(annotation, type) and is_dataclass(annotation):
        return _normalize_for_model(value, annotation)
    return value


def _fallback_load(raw: Any, model: type[T]) -> T:
    if not is_dataclass(model):
        return raw  # type: ignore[return-value]
    if not isinstance(raw, Mapping):
        raise TypeError(f"Expected object for {model.__name__}, got {type(raw).__name__}")
    kwargs: dict[str, Any] = {}
    for field in fields(model):
        if field.name in raw:
            kwargs[field.name] = _coerce_value(raw[field.name], field.type)
            continue
        if field.default is not MISSING:
            continue
        if field.default_factory is not MISSING:  # type: ignore[attr-defined]
            continue
    return model(**kwargs)  # type: ignore[misc, return-value]


def _coerce_value(value: Any, annotation: Any) -> Any:
    origin = get_origin(annotation)
    args = get_args(annotation)
    if origin is list and args:
        return [_coerce_value(item, args[0]) for item in value]
    if origin is tuple and args:
        item_type = args[0]
        return tuple(_coerce_value(item, item_type) for item in value)
    if origin is dict:
        return dict(value)
    if isinstance(annotation, type) and is_dataclass(annotation) and isinstance(value, Mapping):
        return _fallback_load(value, annotation)
    return value


def _fallback_dump(value: Any) -> Any:
    if is_dataclass(value):
        return {field.name: _fallback_dump(getattr(value, field.name)) for field in fields(value)}
    if isinstance(value, Mapping):
        return {key: _fallback_dump(item) for key, item in value.items()}
    if isinstance(value, tuple):
        return [_fallback_dump(item) for item in value]
    if isinstance(value, list):
        return [_fallback_dump(item) for item in value]
    return value


def _candidate_names(name: str) -> tuple[str, ...]:
    camel = _snake_to_camel(name)
    return (name, camel)


def _snake_to_camel(name: str) -> str:
    parts = name.split("_")
    return parts[0] + "".join(part.capitalize() for part in parts[1:])


def default_mapper() -> DataclassMapper:
    return DataclassMapper()
