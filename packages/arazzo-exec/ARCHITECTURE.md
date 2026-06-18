# arazzo-exec architecture

`arazzo-exec` is built as one Python distribution with optional extras, but the code is split into three public layers:

- `arazzo_exec.core`: AST, parser, source loading, expression/criteria engines, execution planner, runner, events, security primitives, validation, and extension ABCs.
- `arazzo_exec.extensions`: ready-to-use extensions for jobs, runtime controls, in-memory AsyncAPI, Kafka, DB, Temporal, Testcontainers, and future integrations.
- `arazzo_exec.cli`: CLI over the SDK. The CLI package is DI-compatible and keeps the core free from global containers.

## Execution pipeline

```text
parse -> AST -> validate -> plan -> resolve operations -> resolve executors -> run -> events/results
```

The runner is async-first. `ArazzoRunner` is a sync wrapper over `AsyncArazzoRunner`.

## No globals

Core code does not use a global registry or global DI container. Use factories:

```python
from arazzo_exec.extensions import build_default_registry

registry = build_default_registry()
```

Runtime state and injected services are separated:

- `RuntimeServices`: injected services such as source loader, expression engine, criteria engine, event bus, and security policy.
- `RunState`, `WorkflowState`, `StepAttemptState`: mutable execution state for one run.
- `StepExecutionRequest`: explicit request object passed to executors/extensions.

## Operation resolution

Operation resolution is a separate extension point from execution. The planner first normalizes `operationId`, `operationPath`, or `channelPath` into an `OperationReference`, then asks the `OperationResolverRegistry` to produce a `ResolvedOperation`.

Core registers resolvers for:

- `openapi` -> `openapi.http`
- `asyncapi` -> `asyncapi.operation` / `asyncapi.channel`

Custom source types such as GraphQL, gRPC, protobuf, or company registries register their own `OperationResolverRegistration`. Resolver selection follows the same explicit rules as executor selection: zero matches is an error, multiple matches is an ambiguity error, and there is no priority/fallback magic. A workflow can choose a resolver explicitly:

```yaml
x-ae-operationResolver:
  name: company.graphql.schema
```

`PlannedStep.resolved_operation` is passed to the selected executor through `StepExecutionRequest`, so executors do not need to re-load or re-resolve source documents.

## Executor resolution

Executors are selected only through explicit registry registrations:

```python
StepExecutorRegistration(
    name="jobs.local",
    kind=StepExecutorKind.EXTENSION_OPERATION,
    selector=ExtensionFieldSelector("x-ae-job"),
    executor=JobStepExecutor(),
)
```

If more than one executor matches a step, the run fails with an ambiguity error unless the spec uses:

```yaml
x-ae-executor:
  name: kafka.asyncapi
```

There is no priority/fallback magic.

## Extension types

Public extension contracts are ABCs, not protocols:

- `ArazzoExtension`
- `StepExecutor`
- `StepDecorator`
- `StepAssertion`
- `OutputMapper`
- `ExtensionValidator`
- `ExtensionSpecLoader`

A single extension can register several extension points.

## Events

Core events use `CoreEventType` constants, but runtime `ExecutionEvent.type` is a string so extensions can add their own event types. Payloads are typed dataclasses.

Event flow:

```text
ExecutionEvent -> EventProcessor(s) -> EventSink(s)
```

This makes redaction, JSONL logs, CLI output, and future OpenTelemetry export composable.

## Included extensions

`build_default_registry()` registers lightweight extensions:

- runtime controls: `x-ae-timeout`, `x-ae-retry`
- jobs: `x-ae-job`
- in-memory AsyncAPI executor for local tests
- DB: `x-ae-db` primary DB steps and `x-ae-db-assert` post-step assertions, with optional `arazzo-exec[db]` runtime dependencies. SQLite is supported through the standard library for local tests; Postgres/MySQL use optional extras.
- Temporal: `x-ae-temporal` with optional `arazzo-exec[temporal]` runtime dependencies
- Testcontainers runtime resources for Postgres, MySQL, and Redpanda. The extension is registered by default but imports `testcontainers` only when runtime config asks it to start containers.

Kafka is available through `KafkaExtension` or `build_kafka_registry()` and requires `arazzo-exec[kafka]` at runtime. Kafka steps can use explicit `x-ae-kafka.bootstrapServers`, env-backed `bootstrapServersEnv`, runtime `kafka.<connection>.bootstrapServers`, or run-scoped resources such as `kafka.bootstrapServers.default`.


## Resource lifecycle

Runtime resources are managed explicitly through `RuntimeServices.resource_manager`.
The core runner creates a run-scoped `ResourceContext`, starts registered
resources before planning/execution, and stops them in reverse order after the
run. This gives extensions and CLI/DI integrations a stable place to manage
clients, pools, containers, and future Testcontainers resources without using
globals or a service locator.

## Runtime security policy

`x-ae-runtime.security` is applied per run. The runner derives a run-local
`RuntimeServices` instance from the base services instead of mutating the runner,
so the same runner can be configured safely by constructor injection and future DI
containers.

Supported runtime security controls include:

- `dryRun`
- `allowedHosts` / `deniedHosts`
- `allowedMethods`
- `allowFileSources` / `allowRemoteSources`
- `denyPrivateNetwork`
- `allowJobExecution`
- `allowedJobCommands`
- `maxResponseBytes`
- `maxStepTimeoutMs`

HTTP and source loading enforce this policy before side effects. Job execution
also enforces it and supports dry-run without spawning a process.

## Runtime extension controls

Core runner only knows standard Arazzo fields such as `successCriteria` and
`outputs`. Package-specific fields are handled by the runtime extension:

- `x-ae-timeout` -> `StepDecorator`
- `x-ae-retry` -> `StepDecorator`
- `x-ae-successCriteria` -> `StepAssertion`
- `x-ae-assert` -> `StepAssertion`
- `x-ae-outputs` -> `OutputMapper`

This keeps `x-ae-*` behavior explicit and registry-driven instead of hardcoded
inside the runner.

## Auth and env handling

Auth is an extension point. The default auth extension registers a runtime auth
provider that supports bearer tokens, API keys, static headers, and env-backed
headers from runtime config.

Environment references are collected structurally from fields ending in `Env`,
including nested mappings such as `headerEnv` and extension specs such as
`dsnEnv` or `bootstrapServersEnv`. The CLI `env-check` command reports missing
environment variables with JSON pointer locations.

## Custom extension loading

The package now supports two non-global ways to load external extensions:

1. explicit references, intended for SDK and CLI usage:

```python
from arazzo_exec import ExtensionRegistry, load_extension_reference

registry = ExtensionRegistry()
for extension in load_extension_reference("my_package.arazzo:MyExtension"):
    registry.register_extension(extension)
```

2. Python entry point discovery, intended for third-party packages:

```toml
[project.entry-points."arazzo_exec.extensions"]
my_extension = "my_package.arazzo:MyExtension"
```

Discovery is opt-in and mutates only the registry object passed by the caller:

```python
from arazzo_exec import register_entry_point_extensions
from arazzo_exec.extensions import build_default_registry

registry = build_default_registry()
register_entry_point_extensions(registry)
```

The CLI exposes the same model:

```bash
arazzo-exec run workflow.yaml --extension my_package.arazzo:MyExtension
arazzo-exec run workflow.yaml --discover-extensions
arazzo-exec extensions --extension my_package.arazzo:MyExtension
```

Extension registration names are unique across operation resolvers, executors, decorators, assertions,
and output mappers. This keeps `inspect` output and ambiguity errors stable and
prevents accidental override-by-registration-order behavior.

## Event reading

Events can be consumed in-memory or from JSONL. `WorkflowResult.event_reader()`
and `EventRecorder.reader()` expose filtering helpers such as `by_type`,
`by_step`, `errors`, `failed_steps`, `timeline`, and `count_by_type`.

```python
result = runner.run("happyPath")
reader = result.event_reader()
print(reader.count_by_type())
print(reader.failed_steps())
```

JSONL logs can be read back without reconstructing typed payload dataclasses:

```python
from arazzo_exec import JsonlEventLog

reader = JsonlEventLog.read("events.jsonl")
print(reader.by_type("step.failed"))
```

The CLI can inspect event logs:

```bash
arazzo-exec events events.jsonl --count-by-type
arazzo-exec events events.jsonl --errors
arazzo-exec events events.jsonl --step createInvoice --format json
```

## Source resolution hardening

OpenAPI and AsyncAPI operation resolution share a per-run source cache through
`RunState.source_index`, so multiple steps referencing the same source do not
reload it repeatedly. `operationPath` supports JSON pointers for OpenAPI
operations and AsyncAPI operations/channels, including escaped pointer tokens.

Examples:

```yaml
operationPath: $sourceDescriptions.api#/paths/~1items/get
operationPath: $sourceDescriptions.events#/operations/publishOrder
operationPath: $sourceDescriptions.events#/channels/orders
```

## Source resolution and OpenAPI operation references

Source documents are cached in `RunState.source_index` for the duration of one
run. Executors receive the same run state, so repeated HTTP/AsyncAPI steps do not
reload the same `sourceDescription` file or URL for every step. The cache is
run-scoped, not global, which keeps SDK usage deterministic and DI-friendly.

The default source resolver supports OpenAPI `operationId` references and
`operationPath` JSON pointers:

```yaml
operationId: $sourceDescriptions.api.createInvoice
operationPath: $sourceDescriptions.api#/paths/~1invoices/post
operationPath: '#/paths/~1invoices/post'  # allowed when there is exactly one OpenAPI source
```

For SDK tests and embedded usage, `MemorySourceLoader` can provide OpenAPI or
AsyncAPI source documents without touching the filesystem or network:

```python
from arazzo_exec import ArazzoRunner, MemorySourceLoader, RuntimeServices

services = RuntimeServices.default_local()
services = RuntimeServices(
    source_loader=MemorySourceLoader({"api": openapi_document}),
    expression_engine=services.expression_engine,
    criteria_engine=services.criteria_engine,
    event_bus=services.event_bus,
    security_policy=services.security_policy,
    resource_manager=services.resource_manager,
)

runner = ArazzoRunner.from_path("workflow.arazzo.yaml", services=services)
```

HTTP base URL resolution is explicit but convenient. Runtime config wins over the
contract, then `AE_BASE_URL`, then OpenAPI `servers[0].url`:

```yaml
x-ae-runtime:
  baseUrls:
    billing-api: https://billing.example.com/v1
```

## Runtime resources and ResourceStore

Runtime resources are now registered through `ExtensionRegistry`, started once per
run, and stopped after result finalization. They expose run-scoped handles through
`ResourceStore`, which is intentionally smaller than a DI container: DI builds the
objects, while `ResourceStore` exposes resources that only exist during a concrete
workflow run.

```python
from dataclasses import dataclass

from arazzo_exec import RuntimeResource, ResourceContext

@dataclass(slots=True)
class CompanyResource(RuntimeResource):
    async def start(self, context: ResourceContext) -> None:
        context.resources.set("company.client", object())

    async def stop(self, context: ResourceContext) -> None:
        context.resources.remove("company.client")
```

Extensions register resources explicitly:

```python
registry.register_runtime_resource(CompanyResource())
```

Executors can read them through `StepExecutionRequest.resources`:

```python
client = request.resources.require("company.client")
```

Resource lifecycle emits typed core events:

```text
resource.starting
resource.started
resource.stopping
resource.stopped
resource.failed
```

`WorkflowResult.events` includes stop events because result creation is delayed
until after resource shutdown. This keeps SDK and CLI event logs complete.

The DB extension uses the same lifecycle for deterministic SQLite integration
runs. A run-scoped in-memory database can be declared in `x-ae-runtime`:

```yaml
x-ae-runtime:
  database:
    connections:
      billing:
        dsn: sqlite:///:memory:
        init:
          - create table invoices (id text primary key, status text)
          - insert into invoices (id, status) values ('inv-1', 'CREATED')
```

Then DB steps use the named run-scoped connection:

```yaml
x-ae-db:
  connection: billing
  queryOne: select status from invoices where id = :invoice_id
  args:
    invoice_id: $inputs.invoiceId
```

This is the same extension point where Postgres/MySQL pools, Kafka producers,
Temporal clients, and Testcontainers-managed services should plug in next.


## Testcontainers runtime resources

The Testcontainers extension is optional at dependency level but safe to keep in
the default registry. It only imports `testcontainers` when runtime config
contains container declarations.

```yaml
x-ae-runtime:
  testcontainers:
    postgres:
      billing:
        image: postgres:16-alpine
        database: app
    redpanda:
      default:
        image: docker.redpanda.com/redpandadata/redpanda:latest
```

Started containers are exposed through the same run-scoped `ResourceStore` used
by other resources:

```text
container.postgres.billing
db.dsn.billing
container.redpanda.default
kafka.bootstrapServers.default
```

That means DB and Kafka extensions do not need to know whether the backing
service came from env config, a DI container, a local process, or Testcontainers.
They just read the resource keys produced for the current run.

## Documentation map

The architecture document describes internal design choices. User-facing and extension-facing details live in focused docs:

- `README.md`: SDK/CLI quick start and package overview.
- `docs/CLI.md`: command reference.
- `docs/EXTENSIONS.md`: custom extension authoring and registry model.
- `docs/EVENTS.md`: event model, readers, JSONL logs, and redaction.
- `docs/SECURITY.md`: runtime security policy and safe execution guidance.

## Mapping layer and adaptix

Extension specs are loaded through an injectable `DataclassMapper`. When `adaptix`
is installed, the mapper delegates object construction to a per-instance
`Retort`; otherwise it uses a small fallback dataclass loader. Raw Arazzo specs
are normalized before loading so camelCase YAML keys such as `queryOne`,
`dsnEnv`, and `bootstrapServersEnv` map consistently to Python dataclass fields
such as `query_one`, `dsn_env`, and `bootstrap_servers_env` in both paths.
