from __future__ import annotations

from dataclasses import dataclass

from arazzo_exec.core import RuntimeServices
from arazzo_exec.core.extensions import ExtensionRegistry

from .providers import build_cli_registry, build_cli_services


@dataclass(frozen=True, slots=True)
class CliContainer:
    registry: ExtensionRegistry
    services: RuntimeServices


def build_container() -> CliContainer:
    return CliContainer(registry=build_cli_registry(), services=build_cli_services())
