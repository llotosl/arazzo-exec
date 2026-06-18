from __future__ import annotations

from arazzo_exec.core.execution import build_core_registry
from arazzo_exec.core.extensions import ExtensionRegistry

from .asyncapi import InMemoryAsyncApiExtension
from .auth import AuthExtension
from .db import DbExtension
from .jobs import JobExtension
from .kafka import KafkaExtension
from .runtime import RuntimeControlsExtension
from .temporal import TemporalExtension
from .testcontainers import TestcontainersExtension


def build_default_registry() -> ExtensionRegistry:
    registry = build_core_registry()
    registry.register_extension(RuntimeControlsExtension())
    registry.register_extension(AuthExtension())
    registry.register_extension(JobExtension())
    registry.register_extension(InMemoryAsyncApiExtension())
    registry.register_extension(DbExtension())
    registry.register_extension(TemporalExtension())
    registry.register_extension(TestcontainersExtension())
    return registry


def build_kafka_registry() -> ExtensionRegistry:
    registry = build_default_registry()
    registry.register_extension(KafkaExtension())
    return registry


def default_extension_registry() -> ExtensionRegistry:
    return build_default_registry()


__all__ = [
    "AuthExtension",
    "DbExtension",
    "InMemoryAsyncApiExtension",
    "JobExtension",
    "KafkaExtension",
    "RuntimeControlsExtension",
    "TemporalExtension",
    "TestcontainersExtension",
    "build_default_registry",
    "build_kafka_registry",
    "default_extension_registry",
]
