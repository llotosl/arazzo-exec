from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import MutableMapping, Sequence
from dataclasses import dataclass, field
from typing import Any, TYPE_CHECKING, TypeVar, cast

from arazzo_exec.core.events import CoreEventType, EventSeverity, ExecutionEvent, ResourceLifecyclePayload

if TYPE_CHECKING:  # pragma: no cover
    from arazzo_exec.core.ast import ArazzoDocument
    from arazzo_exec.core.events import EventBus

T = TypeVar("T")


@dataclass(slots=True)
class ResourceStore:
    """Run-scoped object store populated by runtime resources.

    This is deliberately not a DI container. The DI/container layer builds resources;
    ResourceStore only exposes handles that are created for a concrete run, such as
    pools, brokers, started containers, or temporary directories.
    """

    _values: MutableMapping[str, Any] = field(default_factory=dict)

    def set(self, key: str, value: Any) -> None:
        self._values[key] = value

    def get(self, key: str, default: T | None = None) -> Any | T | None:
        return self._values.get(key, default)

    def require(self, key: str, expected_type: type[T] | None = None) -> T | Any:
        if key not in self._values:
            raise KeyError(f"Runtime resource is not available: {key}")
        value = self._values[key]
        if expected_type is not None and not isinstance(value, expected_type):
            raise TypeError(f"Runtime resource {key!r} is {type(value).__name__}, expected {expected_type.__name__}")
        return cast(T, value)

    def remove(self, key: str) -> Any | None:
        return self._values.pop(key, None)

    def contains(self, key: str) -> bool:
        return key in self._values

    def keys(self) -> tuple[str, ...]:
        return tuple(self._values.keys())

    def by_prefix(self, prefix: str) -> dict[str, Any]:
        return {key: value for key, value in self._values.items() if key.startswith(prefix)}


@dataclass(frozen=True, slots=True)
class ResourceContext:
    document: "ArazzoDocument"
    run_id: str
    workflow_id: str
    runtime: dict[str, Any]
    resources: ResourceStore
    event_bus: "EventBus"


class RuntimeResource(ABC):
    @property
    def name(self) -> str:
        return self.__class__.__name__

    def should_start(self, context: ResourceContext) -> bool:
        return True

    @abstractmethod
    async def start(self, context: ResourceContext) -> None:
        raise NotImplementedError

    @abstractmethod
    async def stop(self, context: ResourceContext) -> None:
        raise NotImplementedError


@dataclass(frozen=True, slots=True)
class ResourceLease:
    context: ResourceContext
    started_resources: tuple[RuntimeResource, ...]


@dataclass(frozen=True, slots=True)
class ResourceManager:
    resources: Sequence[RuntimeResource] = field(default_factory=tuple)

    def with_resources(self, resources: Sequence[RuntimeResource]) -> "ResourceManager":
        if not resources:
            return self
        return ResourceManager(resources=tuple(self.resources) + tuple(resources))

    async def start(self, context: ResourceContext) -> ResourceLease:
        started: list[RuntimeResource] = []
        try:
            for resource in self.resources:
                if not resource.should_start(context):
                    continue
                await _emit_resource_event(context, CoreEventType.RESOURCE_STARTING, resource)
                await resource.start(context)
                started.append(resource)
                await _emit_resource_event(context, CoreEventType.RESOURCE_STARTED, resource)
        except Exception as exc:
            await _emit_resource_event(context, CoreEventType.RESOURCE_FAILED, resource if "resource" in locals() else None, error=exc)
            await self.stop(ResourceLease(context=context, started_resources=tuple(started)))
            raise
        return ResourceLease(context=context, started_resources=tuple(started))

    async def stop(self, lease: ResourceLease) -> None:
        errors: list[BaseException] = []
        for resource in reversed(lease.started_resources):
            try:
                await _emit_resource_event(lease.context, CoreEventType.RESOURCE_STOPPING, resource)
                await resource.stop(lease.context)
                await _emit_resource_event(lease.context, CoreEventType.RESOURCE_STOPPED, resource)
            except BaseException as exc:  # noqa: BLE001 - keep closing remaining resources.
                errors.append(exc)
                await _emit_resource_event(lease.context, CoreEventType.RESOURCE_FAILED, resource, error=exc)
        if errors:
            raise errors[0]


async def _emit_resource_event(context: ResourceContext, event_type: str, resource: RuntimeResource | None, *, error: BaseException | None = None) -> None:
    await context.event_bus.emit(
        ExecutionEvent.create(
            run_id=context.run_id,
            type=event_type,
            severity=EventSeverity.ERROR if error is not None else EventSeverity.INFO,
            workflow_id=context.workflow_id,
            payload=ResourceLifecyclePayload(
                resource_name=resource.name if resource is not None else "unknown",
                resource_type=resource.__class__.__name__ if resource is not None else "unknown",
                error_type=None if error is None else error.__class__.__name__,
                error_message=None if error is None else str(error),
            ),
        )
    )


__all__ = ["ResourceContext", "ResourceLease", "ResourceManager", "ResourceStore", "RuntimeResource"]
