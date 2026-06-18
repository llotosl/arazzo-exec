from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Mapping

from arazzo_exec.core.io.source_index import SourceIndex

from .resources import ResourceStore
from .result import StepResult


@dataclass(slots=True)
class RunState:
    run_id: str
    workflow_id: str
    inputs: Mapping[str, Any]
    runtime: Mapping[str, Any]
    workflow_outputs: dict[str, Any] = field(default_factory=dict)
    step_results: dict[str, StepResult] = field(default_factory=dict)
    failed_steps: set[str] = field(default_factory=set)
    source_index: SourceIndex = field(default_factory=SourceIndex)
    metadata: dict[str, Any] = field(default_factory=dict)
    resources: ResourceStore = field(default_factory=ResourceStore)


@dataclass(slots=True)
class WorkflowState:
    workflow_id: str
    completed_step_ids: set[str] = field(default_factory=set)


@dataclass(slots=True)
class StepAttemptState:
    step_id: str
    attempt: int
    metadata: dict[str, Any] = field(default_factory=dict)
    resources: ResourceStore = field(default_factory=ResourceStore)
