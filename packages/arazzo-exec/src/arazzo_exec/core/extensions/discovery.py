from __future__ import annotations

import inspect
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from importlib import import_module, metadata
from typing import TYPE_CHECKING, Any

from .abc import ArazzoExtension

if TYPE_CHECKING:  # pragma: no cover
    from .registry import ExtensionRegistry

ENTRY_POINT_GROUP = "arazzo_exec.extensions"


class ExtensionLoadError(RuntimeError):
    """Raised when an extension cannot be loaded or does not implement the public API."""


@dataclass(frozen=True, slots=True)
class LoadedExtension:
    reference: str
    extension: ArazzoExtension


def load_extension_reference(reference: str) -> tuple[ArazzoExtension, ...]:
    """Load one or more extensions from ``module:attribute``.

    The referenced object may be:

    - an ``ArazzoExtension`` instance;
    - an ``ArazzoExtension`` subclass with a no-argument constructor;
    - a no-argument factory returning one extension or an iterable of extensions.

    The function is intentionally explicit and has no global side effects.
    """

    module_name, separator, attribute_path = reference.partition(":")
    if not separator or not module_name or not attribute_path:
        raise ExtensionLoadError(f"Extension reference must be 'module:attribute', got {reference!r}")
    try:
        obj: Any = import_module(module_name)
    except Exception as exc:  # noqa: BLE001 - wrap import errors with the user reference.
        raise ExtensionLoadError(f"Cannot import extension module {module_name!r}: {exc}") from exc
    try:
        for part in attribute_path.split("."):
            obj = getattr(obj, part)
    except AttributeError as exc:
        raise ExtensionLoadError(f"Extension reference {reference!r} does not exist") from exc
    return _coerce_extension_result(reference, obj)


def discover_extensions(*, group: str = ENTRY_POINT_GROUP) -> tuple[LoadedExtension, ...]:
    """Load extensions exposed through Python entry points.

    Third-party packages should declare entry points under the
    ``arazzo_exec.extensions`` group. Discovery returns loaded extensions but
    does not mutate a registry.
    """

    try:
        entry_points = metadata.entry_points()
        if hasattr(entry_points, "select"):
            selected = entry_points.select(group=group)  # type: ignore[union-attr]
        else:  # pragma: no cover - compatibility for old importlib.metadata APIs.
            selected = entry_points.get(group, ())  # type: ignore[assignment,attr-defined]
    except Exception as exc:  # noqa: BLE001 - discovery errors should be actionable.
        raise ExtensionLoadError(f"Cannot read extension entry points for group {group!r}: {exc}") from exc
    loaded: list[LoadedExtension] = []
    for entry_point in selected:
        reference = entry_point.value
        try:
            value = entry_point.load()
        except Exception as exc:  # noqa: BLE001 - keep the failing entry point name.
            raise ExtensionLoadError(f"Cannot load extension entry point {entry_point.name!r}: {exc}") from exc
        for extension in _coerce_extension_result(reference or entry_point.name, value):
            loaded.append(LoadedExtension(reference=reference or entry_point.name, extension=extension))
    return tuple(loaded)


def register_loaded_extensions(registry: "ExtensionRegistry", loaded: Sequence[LoadedExtension]) -> "ExtensionRegistry":
    for item in loaded:
        registry.register_extension(item.extension)
    return registry


def register_entry_point_extensions(registry: "ExtensionRegistry", *, group: str = ENTRY_POINT_GROUP) -> "ExtensionRegistry":
    return register_loaded_extensions(registry, discover_extensions(group=group))


def register_extension_references(registry: "ExtensionRegistry", references: Iterable[str]) -> "ExtensionRegistry":
    for reference in references:
        for extension in load_extension_reference(reference):
            registry.register_extension(extension)
    return registry


def _coerce_extension_result(reference: str, value: Any) -> tuple[ArazzoExtension, ...]:
    if inspect.isclass(value) and issubclass(value, ArazzoExtension):
        try:
            value = value()
        except Exception as exc:  # noqa: BLE001 - constructor errors should include the reference.
            raise ExtensionLoadError(f"Cannot instantiate extension class {reference!r}: {exc}") from exc
    elif callable(value) and not isinstance(value, ArazzoExtension):
        try:
            value = value()
        except Exception as exc:  # noqa: BLE001 - factory errors should include the reference.
            raise ExtensionLoadError(f"Extension factory {reference!r} failed: {exc}") from exc

    if isinstance(value, ArazzoExtension):
        return (value,)

    if isinstance(value, Iterable) and not isinstance(value, (str, bytes, bytearray, dict)):
        extensions: list[ArazzoExtension] = []
        for index, item in enumerate(value):
            if not isinstance(item, ArazzoExtension):
                raise ExtensionLoadError(
                    f"Extension iterable {reference!r} item {index} is {type(item).__name__}, expected ArazzoExtension"
                )
            extensions.append(item)
        return tuple(extensions)

    raise ExtensionLoadError(f"Extension reference {reference!r} returned {type(value).__name__}, expected ArazzoExtension")
