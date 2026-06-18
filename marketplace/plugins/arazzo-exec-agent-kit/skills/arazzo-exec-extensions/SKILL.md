---
name: arazzo-exec-extensions
description: Create or connect repo-local arazzo-exec custom extensions, including x-company-* step executors and custom OperationResolverRegistry source types.
---

Use this skill when a workflow references custom `x-company-*`, `x-team-*`, custom source types such as `graphql` or `grpc`, or when the user asks to add a custom `arazzo-exec` extension.

## Rules

- Keep company/project behavior under `x-company-*`, `x-team-*`, or another project namespace.
- Do not put project-specific behavior into `x-ae-*`.
- Do not modify core runner for project behavior.
- Prefer repo-local extensions loaded with `--extension module:object`.
- Use package entry points only for reusable extension packages.
- Keep heavy dependencies lazy-imported inside executors/resources.
- Add validation for required fields and env vars when practical.

## Minimal step executor

```python
from dataclasses import dataclass
from typing import Any, Mapping

from arazzo_exec.core import (
    ArazzoExtension,
    ExtensionRegistry,
    StepExecutor,
    StepExecutorKind,
    StepExecutorRegistration,
    StepResult,
)
from arazzo_exec.core.executors import ExtensionFieldSelector
from arazzo_exec.core.extensions import ExtensionManifest


@dataclass(frozen=True, slots=True)
class CompanyCheckExecutor(StepExecutor):
    async def execute(self, request, spec: object | None) -> StepResult:
        data = spec if isinstance(spec, Mapping) else request.step.extensions.require("x-company-check")
        evaluator = request.evaluator()
        actual = evaluator.evaluate(data["actual"])
        expected = evaluator.evaluate(data["expected"])
        success = actual == expected
        if not success:
            return StepResult.failed(request.step.step_id, f"Expected {expected!r}, got {actual!r}")
        return StepResult.succeeded(
            request.step.step_id,
            outputs={"actual": actual, "expected": expected, "success": True},
        )


@dataclass(frozen=True, slots=True)
class CompanyChecksExtension(ArazzoExtension):
    @property
    def manifest(self) -> ExtensionManifest:
        return ExtensionManifest(
            name="company.checks",
            version="1.0.0",
            keys=("x-company-check",),
            package_extra=None,
            description="Company workflow checks.",
        )

    def register(self, registry: ExtensionRegistry) -> None:
        registry.register_step_executor(
            StepExecutorRegistration(
                name="company.check",
                kind=StepExecutorKind.EXTENSION_OPERATION,
                selector=ExtensionFieldSelector("x-company-check"),
                executor=CompanyCheckExecutor(),
            )
        )
```

Run it:

```bash
PYTHONPATH=. arazzo-exec run specs/workflow.arazzo.yaml \
  --workflow customExtensionFlow \
  --input specs/input.yaml \
  --extension company_arazzo_ext:CompanyChecksExtension \
  --events-jsonl events.jsonl
```

## Entry point for reusable packages

```toml
[project.entry-points."arazzo_exec.extensions"]
company-checks = "company_arazzo_ext:CompanyChecksExtension"
```

Then:

```bash
arazzo-exec run specs/workflow.arazzo.yaml \
  --workflow customExtensionFlow \
  --input specs/input.yaml \
  --discover-extensions
```

## Custom operation resolver

Use an operation resolver when a `sourceDescriptions[*].type` is not built into `arazzo-exec`, or when `operationId`/`operationPath` needs custom semantics.

A resolver answers: what does this operation reference mean?
An executor answers: how is the resolved operation executed?

Register both:

```python
from dataclasses import dataclass
from typing import Any

from arazzo_exec.core import (
    ArazzoExtension,
    ExtensionRegistry,
    OperationResolveRequest,
    OperationResolver,
    OperationResolverRegistration,
    ResolvedOperation,
    SourceTypeOperationResolverSelector,
    StepExecutor,
    StepExecutorKind,
    StepExecutorRegistration,
    StepResult,
)
from arazzo_exec.core.executors import ResolvedOperationKindSelector
from arazzo_exec.core.extensions import ExtensionManifest


@dataclass(frozen=True, slots=True)
class GraphQLOperationMetadata:
    operation_name: str
    document: str


@dataclass(frozen=True, slots=True)
class GraphQLOperationResolver(OperationResolver):
    async def resolve(self, request: OperationResolveRequest) -> ResolvedOperation:
        loaded = await request.load_source()
        document_text = loaded.text
        operation_name = request.reference.value
        return ResolvedOperation(
            resolver_name="company.graphql.schema",
            source_name=request.source.name,
            source_type="graphql",
            source_url=request.source.url,
            reference=request.reference,
            kind="graphql.operation",
            operation_key=operation_name,
            raw_operation={"operationName": operation_name},
            raw_source_document=document_text,
            metadata=GraphQLOperationMetadata(operation_name=operation_name, document=document_text),
            extensions={},
        )


@dataclass(frozen=True, slots=True)
class GraphQLMockExecutor(StepExecutor):
    async def execute(self, request, spec: object | None) -> StepResult:
        operation = request.resolved_operation
        return StepResult.succeeded(
            request.step.step_id,
            outputs={"operation": None if operation is None else operation.operation_key},
            namespaces={"graphql": {"data": {"ok": True}}},
        )


@dataclass(frozen=True, slots=True)
class GraphQLExtension(ArazzoExtension):
    @property
    def manifest(self) -> ExtensionManifest:
        return ExtensionManifest(
            name="company.graphql",
            version="1.0.0",
            keys=("x-company-graphql",),
            package_extra=None,
            description="GraphQL operation resolver and mock executor.",
        )

    def register(self, registry: ExtensionRegistry) -> None:
        registry.register_operation_resolver(
            OperationResolverRegistration(
                name="company.graphql.schema",
                selector=SourceTypeOperationResolverSelector("graphql"),
                resolver=GraphQLOperationResolver(),
                produced_kinds=("graphql.operation",),
            )
        )
        registry.register_step_executor(
            StepExecutorRegistration(
                name="company.graphql.mock",
                kind=StepExecutorKind.STANDARD_OPERATION,
                selector=ResolvedOperationKindSelector("graphql.operation"),
                executor=GraphQLMockExecutor(),
            )
        )
```

Workflow:

```yaml
sourceDescriptions:
  - name: users
    type: graphql
    url: ./schema.graphql

steps:
  - stepId: getUser
    operationId: $sourceDescriptions.users.GetUser
    x-ae-operationResolver:
      name: company.graphql.schema
    x-ae-executor:
      name: company.graphql.mock
```
