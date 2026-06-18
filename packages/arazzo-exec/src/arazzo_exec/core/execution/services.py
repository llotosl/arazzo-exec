from __future__ import annotations

from dataclasses import dataclass, field, replace

from arazzo_exec.core.criteria import CriteriaEngine
from arazzo_exec.core.events import EventBus, EventProcessor, NullEventSink, RedactionEventProcessor, RedactionPolicy
from arazzo_exec.core.expressions import ExpressionEngine, ExpressionNamespace
from arazzo_exec.core.io import DefaultSourceLoader, SourceLoader
from arazzo_exec.core.security import SecurityPolicy

from .resources import ResourceManager


@dataclass(frozen=True, slots=True)
class RuntimeServices:
    source_loader: SourceLoader = field(default_factory=DefaultSourceLoader)
    expression_engine: ExpressionEngine = field(default_factory=ExpressionEngine)
    criteria_engine: CriteriaEngine = field(default_factory=CriteriaEngine)
    event_bus: EventBus = field(default_factory=lambda: EventBus(sinks=(NullEventSink(),), processors=(RedactionEventProcessor(),)))
    security_policy: SecurityPolicy = field(default_factory=lambda: SecurityPolicy())
    resource_manager: ResourceManager = field(default_factory=ResourceManager)

    @classmethod
    def default_local(cls, *, namespaces: dict[str, ExpressionNamespace] | None = None, event_bus: EventBus | None = None) -> "RuntimeServices":
        return cls(
            expression_engine=ExpressionEngine(namespaces=namespaces or {}),
            event_bus=event_bus or EventBus(sinks=(NullEventSink(),), processors=(RedactionEventProcessor(),)),
        )

    def with_expression_namespaces(self, namespaces: dict[str, ExpressionNamespace]) -> "RuntimeServices":
        if not namespaces:
            return self
        return replace(self, expression_engine=ExpressionEngine(namespaces={**self.expression_engine.namespaces, **namespaces}))

    def with_resources(self, resources) -> "RuntimeServices":
        return replace(self, resource_manager=self.resource_manager.with_resources(tuple(resources)))

    def with_security_policy(self, policy: SecurityPolicy) -> "RuntimeServices":
        loader = self.source_loader
        with_policy = getattr(loader, "with_policy", None)
        if callable(with_policy):
            loader = with_policy(policy)
        return replace(self, security_policy=policy, source_loader=loader, event_bus=_event_bus_with_redaction_policy(self.event_bus, policy))

    def for_runtime(self, runtime: dict[str, object] | None) -> "RuntimeServices":
        policy = SecurityPolicy.from_runtime(runtime or {}, base=self.security_policy)
        return self.with_security_policy(policy)


def _event_bus_with_redaction_policy(event_bus: EventBus, policy: SecurityPolicy) -> EventBus:
    redaction = RedactionEventProcessor(RedactionPolicy(secret_header_names=tuple(header.lower() for header in policy.redact_headers)))
    processors: list[EventProcessor] = []
    replaced = False
    for processor in event_bus.processors:
        if isinstance(processor, RedactionEventProcessor):
            if not replaced:
                processors.append(redaction)
                replaced = True
            continue
        processors.append(processor)
    if not replaced:
        processors.append(redaction)
    return EventBus(sinks=event_bus.sinks, processors=tuple(processors))
