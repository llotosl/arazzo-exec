from __future__ import annotations

from dataclasses import dataclass, field

from arazzo_exec.core.extensions import ArazzoExtension, ExtensionManifest, ExtensionRegistry

from .resources import TestcontainersResource


@dataclass(frozen=True, slots=True)
class TestcontainersExtension(ArazzoExtension):
    resource: TestcontainersResource = field(default_factory=TestcontainersResource)

    @property
    def manifest(self) -> ExtensionManifest:
        return ExtensionManifest(
            name="arazzo_exec.testcontainers",
            version="1.0.0",
            keys=("x-ae-runtime",),
            package_extra="containers",
            description="Optional run-scoped Testcontainers resources for Postgres, MySQL, and Redpanda.",
        )

    def register(self, registry: ExtensionRegistry) -> None:
        registry.register_runtime_resource(self.resource)


__all__ = ["TestcontainersExtension"]
