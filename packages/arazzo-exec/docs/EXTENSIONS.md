# Extension authoring

`arazzo-exec` extensions are explicit, registry-driven, and ABC-based.

The core package does not know about DB, Temporal, Kafka, Testcontainers, or company-specific behavior. Those capabilities are added through extension points registered on an `ExtensionRegistry` instance.

There are no global extension registries.

## Namespace policy

Built-in package extensions use `x-ae-*`.

User/vendor extensions should use a unique namespace:

```text
x-company-*
x-team-*
x-product-*
```

Unknown `x-ae-*` keys are executable-profile errors by default. Unknown user/vendor `x-*` keys are allowed unless the caller tightens `ExtensionPolicy`.

Reserved Arazzo/OpenAPI Initiative prefixes should not be used by this package or by user extensions:

```text
x-oai-*
x-oas-*
x-arazzo*
```

## Extension manifest

Every extension exposes a manifest:

```python
from dataclasses import dataclass

from arazzo_exec.core import ArazzoExtension, ExtensionManifest, ExtensionRegistry


@dataclass(frozen=True, slots=True)
class CompanyExtension(ArazzoExtension):
    @property
    def manifest(self) -> ExtensionManifest:
        return ExtensionManifest(
            name="company.check",
            version="1.0.0",
            keys=("x-company-check",),
            package_extra=None,
            description="Company custom checks.",
        )

    def register(self, registry: ExtensionRegistry) -> None:
        ...
```

The manifest is used by validation, CLI `extensions`, docs, and future compatibility checks.

## Extension points

An extension can register one or more extension points:

```text
OperationResolver  resolves operationId/operationPath/channelPath into a ResolvedOperation
StepExecutor       primary executor for a step
StepDecorator      wrapper around the primary executor
StepAssertion      post-step assertion
OutputMapper       maps extra outputs after step execution
ExtensionValidator extension-specific validation
AuthProvider       headers/auth for operation executors
ExpressionNamespace custom runtime expression root
RuntimeResource    run-scoped lifecycle resource
EventProcessor     redaction/enrichment before events reach sinks
```

## Operation resolver

An `OperationResolver` converts a standard Arazzo operation reference into a typed `ResolvedOperation`. This is the right extension point for new source types such as GraphQL, gRPC/protobuf, Avro registries, or company API catalogs.

A resolver should not execute anything. It should load the source through `request.load_source()`, resolve the operation, and return a `ResolvedOperation` with a stable `kind`.

```python
from dataclasses import dataclass

from arazzo_exec.core.operations import (
    OperationResolveRequest,
    OperationResolver,
    OperationResolverRegistration,
    ResolvedOperation,
    SourceTypeOperationResolverSelector,
)


@dataclass(frozen=True, slots=True)
class GraphQLOperationMetadata:
    operation_name: str
    operation_kind: str


class GraphQLOperationResolver(OperationResolver):
    async def resolve(self, request: OperationResolveRequest) -> ResolvedOperation:
        loaded = await request.load_source()
        operation = loaded.document["operations"][request.reference.value]
        return ResolvedOperation(
            resolver_name="company.graphql.schema",
            source_name=request.source.name,
            source_type="graphql",
            source_url=request.source.url,
            reference=request.reference,
            kind="graphql.operation",
            operation_key=request.reference.value,
            raw_operation=operation,
            raw_source_document=loaded.document,
            metadata=GraphQLOperationMetadata(
                operation_name=request.reference.value,
                operation_kind=operation.get("kind", "query"),
            ),
        )


registry.register_operation_resolver(
    OperationResolverRegistration(
        name="company.graphql.schema",
        selector=SourceTypeOperationResolverSelector("graphql"),
        resolver=GraphQLOperationResolver(),
        produced_kinds=("graphql.operation",),
    )
)
```

Then register an executor for the resolved operation kind:

```python
from arazzo_exec.core import StepExecutorKind, StepExecutorRegistration
from arazzo_exec.core.executors import ResolvedOperationKindSelector

registry.register_step_executor(
    StepExecutorRegistration(
        name="company.graphql.http",
        kind=StepExecutorKind.STANDARD_OPERATION,
        selector=ResolvedOperationKindSelector("graphql.operation"),
        executor=GraphQLHttpExecutor(),
    )
)
```

Arazzo can then use a custom source type:

```yaml
sourceDescriptions:
  - name: users
    type: graphql
    url: ./schema.graphql

workflows:
  - workflowId: getUserFlow
    steps:
      - stepId: getUser
        operationId: $sourceDescriptions.users.GetUser
        x-ae-executor:
          name: company.graphql.http
```

Use `x-ae-operationResolver.name` only when more than one resolver intentionally matches the same source/reference.

## Step executor

A `StepExecutor` owns the whole step execution.

Example Arazzo:

```yaml
- stepId: checkSomething
  x-company-check:
    actual: $steps.create.outputs.status
    expected: CREATED
```

Executor:

```python
from dataclasses import dataclass
from typing import Any

from arazzo_exec.core import StepExecutor, StepResult


@dataclass(frozen=True, slots=True)
class CompanyCheckExecutor(StepExecutor):
    async def execute(self, request, spec: Any) -> StepResult:
        evaluator = request.evaluator()
        actual = evaluator.evaluate(spec["actual"])
        expected = evaluator.evaluate(spec["expected"])
        if actual != expected:
            return StepResult.failed(
                request.step.step_id,
                f"Expected {expected!r}, got {actual!r}",
            )
        return StepResult.succeeded(
            request.step.step_id,
            outputs={"actual": actual, "expected": expected, "success": True},
            data={"actual": actual, "expected": expected},
        )
```

Registration:

```python
from arazzo_exec.core import StepExecutorKind, StepExecutorRegistration
from arazzo_exec.core.executors import ExtensionFieldSelector

registry.register_step_executor(
    StepExecutorRegistration(
        name="company.check",
        kind=StepExecutorKind.EXTENSION_OPERATION,
        selector=ExtensionFieldSelector("x-company-check"),
        executor=CompanyCheckExecutor(),
    )
)
```

## Typed extension specs

For stable extensions, prefer typed dataclass specs instead of raw dicts.

```python
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class CompanyCheckSpec:
    actual: str
    expected: str
```

Register with a spec loader:

```python
from arazzo_exec.core.extensions import DataclassExtensionSpecLoader

registry.register_step_executor(
    StepExecutorRegistration(
        name="company.check",
        kind=StepExecutorKind.EXTENSION_OPERATION,
        selector=ExtensionFieldSelector("x-company-check"),
        executor=CompanyCheckExecutor(),
        spec_loader=DataclassExtensionSpecLoader("x-company-check", CompanyCheckSpec),
    )
)
```

The mapping layer uses `adaptix.Retort` when `adaptix` is installed and falls back to a small dataclass mapper when it is not.

## Step decorator

A decorator wraps the primary step executor.

Use this for behavior such as timeout, retry, tracing, custom metrics, or request mutation.

```python
from dataclasses import dataclass

from arazzo_exec.core.extensions import StepDecorator


@dataclass(frozen=True, slots=True)
class CompanyTraceDecorator(StepDecorator):
    async def execute(self, request, spec, next_executor):
        await request.services.event_bus.emit(...)
        return await next_executor(request)
```

Arazzo:

```yaml
- stepId: createInvoice
  operationId: $sourceDescriptions.billing.createInvoice
  x-company-trace:
    spanName: invoice.create
```

Registration:

```python
registry.register_step_decorator(...)
```

## Step assertion

Assertions run after a successful primary step and after standard step outputs are mapped.

Use this for DB assertions, custom contract assertions, side-channel checks, or Temporal state checks.

```python
from dataclasses import dataclass

from arazzo_exec.core import AssertionResult
from arazzo_exec.core.extensions import StepAssertion


@dataclass(frozen=True, slots=True)
class CompanyAssertion(StepAssertion):
    async def assert_after(self, request, spec, result) -> AssertionResult:
        actual = request.evaluator(current_result=result).evaluate(spec["actual"])
        expected = request.evaluator(current_result=result).evaluate(spec["expected"])
        return AssertionResult(
            name="company.assert",
            success=actual == expected,
            message=None if actual == expected else f"Expected {expected!r}, got {actual!r}",
        )
```

Arazzo:

```yaml
- stepId: createInvoice
  operationId: $sourceDescriptions.billing.createInvoice
  x-company-assert:
    actual: $response.body.status
    expected: CREATED
```

## Output mapper

Output mappers add or override `StepResult.outputs`.

Arazzo:

```yaml
- stepId: createInvoice
  operationId: $sourceDescriptions.billing.createInvoice
  x-company-outputs:
    invoiceId: $response.body.id
    tenant: $inputs.tenant
```

This is the same architectural pattern used by built-in `x-ae-outputs`.

## Executor selection rules

Executor selection is explicit and deterministic:

1. The registry resolves all matching primary step executors.
2. If `x-ae-executor.name` is present, matches are filtered to that name.
3. Zero matches is an executor-not-found error.
4. More than one match is an ambiguity error.
5. There is no priority or registration-order fallback.

Use `arazzo-exec inspect` to debug selected executors.

## Loading extensions manually

SDK:

```python
from arazzo_exec.extensions import build_default_registry
from my_package.arazzo import CompanyExtension

registry = build_default_registry()
registry.register_extension(CompanyExtension())
```

CLI:

```bash
arazzo-exec run workflow.arazzo.yaml \
  --workflow happyPath \
  --extension my_package.arazzo:CompanyExtension
```

The object reference can point to an extension class, extension instance, or factory function returning an extension or list of extensions.

## Loading extensions through entry points

Third-party package:

```toml
[project.entry-points."arazzo_exec.extensions"]
company = "my_package.arazzo:CompanyExtension"
```

SDK:

```python
from arazzo_exec import register_entry_point_extensions
from arazzo_exec.extensions import build_default_registry

registry = build_default_registry()
register_entry_point_extensions(registry)
```

CLI:

```bash
arazzo-exec run workflow.arazzo.yaml --discover-extensions
```

Discovery is opt-in and mutates only the registry passed by the caller.

## Runtime resources

Use runtime resources for clients, pools, containers, or external services that should be started once per run and stopped reliably.

A resource has access to:

```text
document
run_id
workflow_id
runtime config
ResourceStore
EventBus
```

Resource keys are plain strings. Built-in examples:

```text
db.dsn.billing
kafka.bootstrapServers.default
container.postgres.billing
container.redpanda.default
```

Extensions should document their resource keys and avoid collisions by using a clear prefix.

## Event types from extensions

`ExecutionEvent.type` is stored as `str`, not a closed enum, so extensions can emit their own event types.

Prefer a `StrEnum` for constants in the extension package:

```python
from enum import StrEnum


class CompanyEventType(StrEnum):
    CHECK_STARTED = "company.check.started"
    CHECK_COMPLETED = "company.check.completed"
```

Payloads should be dataclasses when possible.

## Validation

Extensions should register validators for their own `x-*` specs.

Validation should catch:

- wrong field types;
- missing required fields;
- mutually exclusive fields;
- invalid env references;
- impossible executor configuration;
- unsafe or unsupported runtime settings.

Diagnostics should include stable codes and JSON pointers.

## Testing custom extensions

Recommended test layers:

1. Unit test the spec dataclass loader.
2. Unit test the executor with a synthetic `StepExecutionRequest` or a tiny Arazzo document.
3. Test registry resolution with `PlanBuilder` or `arazzo-exec inspect` output.
4. Test CLI loading via `--extension`.
5. Add optional integration tests only for real external services.
