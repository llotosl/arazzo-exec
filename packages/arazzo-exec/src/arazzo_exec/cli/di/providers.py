from __future__ import annotations

from arazzo_exec.core import RuntimeServices
from arazzo_exec.extensions import build_default_registry


def build_cli_registry():
    return build_default_registry()


def build_cli_services() -> RuntimeServices:
    return RuntimeServices.default_local()
