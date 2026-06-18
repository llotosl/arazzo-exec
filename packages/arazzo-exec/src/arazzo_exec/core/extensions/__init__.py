from __future__ import annotations

from .abc import (
    ArazzoExtension,
    ExtensionSpecLoader,
    ExtensionValidator,
    OutputMapper,
    StepAssertion,
    StepDecorator,
    StepExecutor,
    StepExecutorCallable,
)
from .manifest import ExtensionManifest
from .policy import ExtensionPolicy, UnknownExtensionMode
from .spec_loader import DataclassExtensionSpecLoader, RawExtensionSpecLoader

_DISCOVERY_EXPORTS = {
    "ENTRY_POINT_GROUP",
    "ExtensionLoadError",
    "LoadedExtension",
    "discover_extensions",
    "load_extension_reference",
    "register_entry_point_extensions",
    "register_extension_references",
    "register_loaded_extensions",
}


def __getattr__(name: str):
    if name == "ExtensionRegistry":
        from .registry import ExtensionRegistry

        return ExtensionRegistry
    if name in _DISCOVERY_EXPORTS:
        from . import discovery

        return getattr(discovery, name)
    raise AttributeError(name)


__all__ = [
    "ArazzoExtension",
    "DataclassExtensionSpecLoader",
    "ENTRY_POINT_GROUP",
    "ExtensionLoadError",
    "LoadedExtension",
    "discover_extensions",
    "load_extension_reference",
    "register_entry_point_extensions",
    "register_extension_references",
    "register_loaded_extensions",
    "ExtensionManifest",
    "ExtensionPolicy",
    "ExtensionRegistry",
    "ExtensionSpecLoader",
    "ExtensionValidator",
    "OutputMapper",
    "RawExtensionSpecLoader",
    "StepAssertion",
    "StepDecorator",
    "StepExecutor",
    "StepExecutorCallable",
    "UnknownExtensionMode",
]
