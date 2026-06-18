from __future__ import annotations

from dataclasses import dataclass

from arazzo_exec.core.auth import RuntimeAuthProvider
from arazzo_exec.core.extensions import ArazzoExtension, ExtensionManifest, ExtensionRegistry


@dataclass(frozen=True, slots=True)
class AuthExtension(ArazzoExtension):
    provider: RuntimeAuthProvider = RuntimeAuthProvider()

    @property
    def manifest(self) -> ExtensionManifest:
        return ExtensionManifest(
            name="arazzo_exec.auth",
            version="1.0.0",
            keys=("x-ae-runtime", "x-ae-auth"),
            package_extra=None,
            description="Runtime auth provider for API key, bearer token, and custom headers.",
        )

    def register(self, registry: ExtensionRegistry) -> None:
        registry.register_auth_provider(self.provider)
        registry.register_known_extension_keys(("x-ae-auth",))
