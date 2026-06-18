# Operation resolution

`arazzo-exec` separates **operation resolution** from **step execution**.

Operation resolution answers:

```text
What operation does this Arazzo reference point to?
```

Execution answers:

```text
How should this resolved operation be run?
```

This split is what allows the same core runner to support OpenAPI, AsyncAPI, GraphQL, gRPC, company catalogs, mock executors, and multiple AsyncAPI transports without changing the runner.

## Pipeline

```text
Step AST
  -> OperationReference
  -> OperationResolverRegistry
  -> ResolvedOperation
  -> StepExecutorRegistry
  -> PlannedStep
  -> StepExecutor
```

A step such as:

```yaml
- stepId: createInvoice
  operationId: $sourceDescriptions.billing.createInvoice
```

is normalized to an `OperationReference`, resolved by the OpenAPI resolver into a `ResolvedOperation(kind="openapi.http")`, and then executed by the matching OpenAPI HTTP executor.

## Built-in resolvers

The core registry registers these operation resolvers:

```text
core.openapi.operation   source type openapi  -> openapi.http
core.asyncapi.operation  source type asyncapi -> asyncapi.operation / asyncapi.channel
```

OpenAPI supports:

```yaml
operationId: $sourceDescriptions.billing.createInvoice
operationPath: $sourceDescriptions.billing#/paths/~1invoices/post
operationPath: "#/paths/~1invoices/post"   # allowed when the source is unambiguous
```

AsyncAPI supports:

```yaml
operationId: $sourceDescriptions.events.publishOrder
operationPath: $sourceDescriptions.events#/operations/publishOrder
channelPath: $sourceDescriptions.events#/channels/orders.created
```

JSON Pointer escaping is handled according to the usual rules:

```text
~1 -> /
~0 -> ~
```

## Custom source types

Custom source types register an operation resolver and one or more executors.

Example source:

```yaml
sourceDescriptions:
  - name: users
    type: graphql
    url: ./schema.graphql
```

Example workflow step:

```yaml
steps:
  - stepId: getUser
    operationId: $sourceDescriptions.users.GetUser
    x-ae-executor:
      name: company.graphql.http
```

Example resolver registration:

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

Example executor registration:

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

## Resolver override

Resolver selection is intentionally explicit:

```text
zero matches     -> validation/execution error
multiple matches -> ambiguity error
priority         -> not supported
fallback magic   -> not supported
```

When more than one resolver intentionally matches the same source/reference, choose one in the workflow:

```yaml
- stepId: getUser
  operationId: $sourceDescriptions.users.GetUser
  x-ae-operationResolver:
    name: company.graphql.schema
  x-ae-executor:
    name: company.graphql.http
```

`x-ae-operationResolver.name` chooses how to interpret the operation reference.
`x-ae-executor.name` chooses how to execute the resolved operation.

## Source selection

A source reference can be explicit:

```yaml
operationId: $sourceDescriptions.billing.createInvoice
```

or inferred when the document has exactly one source description:

```yaml
operationId: createInvoice
```

If the document has multiple sources and the reference is bare, specify the source:

```yaml
- stepId: createInvoice
  operationId: createInvoice
  x-ae-source: billing
```

`x-ae-source` can also carry a custom effective source type:

```yaml
sourceDescriptions:
  - name: users
    type: graphql
    url: ./schema.graphql
    x-ae-source:
      type: graphql
```

## Inspect output

`arazzo-exec inspect` shows both operation resolution and executor selection:

```text
Step createInvoice
  operation resolver: core.openapi.operation
  operation kind: openapi.http
  operation source: billing
  operation key: createInvoice
  executor: core.openapi.http
```

For AsyncAPI transports:

```text
Step publishOrder
  operation resolver: core.asyncapi.operation
  operation kind: asyncapi.operation
  operation source: events
  operation key: publishOrder
  executor: kafka.asyncapi
```

## Events

Planning emits operation-resolution events:

```text
operation.resolution.started
operation.resolved
operation.resolution.failed
```

These events make it clear which resolver was used before step execution starts.
