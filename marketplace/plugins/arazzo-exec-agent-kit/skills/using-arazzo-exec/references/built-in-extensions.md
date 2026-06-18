# Built-in Functionality and Extensions

Use `arazzo-exec extensions` to list what is registered in the current environment.

## Core

```text
Arazzo parser and typed AST
sourceDescription loading from local/remote YAML/JSON
OpenAPI operation resolver -> openapi.http
AsyncAPI operation resolver -> asyncapi.operation / asyncapi.channel
nested workflow executor
execution planner with explicit and implicit dependencies
parallel independent DAG execution
runtime expressions and namespaces
criteria engine
typed events and JSONL event logs
runtime security policy and redaction
```

Core extension keys:

```text
x-ae-runtime
x-ae-executor
x-ae-inputs
x-ae-parameters
x-ae-source
x-ae-operationResolver
```

## Default Built-ins

### OpenAPI HTTP

Runs OpenAPI operations selected by `operationId` or `operationPath`. Supports path/query/header parameters, JSON request body, auth providers, dry-run, response namespaces, security policy, and events.

### AsyncAPI In-Memory

Runs AsyncAPI send/receive flows without Kafka. Supports `operationId`, `operationPath`, `channelPath`, action `send`/`receive`, headers, correlation IDs, and message namespaces.

### Runtime Controls

```text
x-ae-timeout
x-ae-retry
x-ae-successCriteria
x-ae-assert
x-ae-outputs
```

These provide timeout/retry decorators, criteria assertions, and extra expression-based step outputs.

### Runtime Auth

```text
x-ae-runtime.auth
x-ae-auth
```

Supports static headers, `headerEnv`, bearer token / `bearerEnv`, API key / `apiKeyEnv`, and custom API key header names per source.

### Jobs

```text
x-ae-job
```

Executes local commands with env and timeout. Respects dry-run and job execution security policy.

### DB

```text
x-ae-db
x-ae-db-assert
```

Supports Postgres, MySQL, and SQLite DSNs, `queryOne`, `queryMany`, `execute`, named args, expectations, row/rows/rowCount outputs, and Testcontainers-provided resources.

### Temporal

```text
x-ae-temporal
```

Runs Temporal Python SDK workflows and activities in testing environments. Supports workflow/activity import refs, activities, task queue, workflow ID, args/input, timeout, result namespace, and events.

### Testcontainers

```text
x-ae-runtime.testcontainers
x-ae-runtime.containers
```

Can provide run-scoped Postgres, MySQL, SQLite, and Redpanda/Kafka-compatible resources for DB/Kafka steps. Requires Docker and `arazzo-exec[containers]` or `[all]`.

### Kafka / Redpanda

```text
x-ae-kafka
```

Registered with CLI `--kafka`. Sends and receives JSON messages through Kafka-compatible brokers. Supports bootstrap servers from env/runtime/resource/spec, topic, group ID, key, payload, headers, correlation filtering, and Kafka event types.

### Schemathesis

`arazzo-exec[schemathesis]` and `[all]` install Schemathesis for OpenAPI generative smoke checks. Use it alongside Arazzo workflows when a running HTTP service is available.

## Extension Selection

There is no hidden priority fallback. Each step must resolve to exactly one primary executor.

Use explicit overrides when multiple matches are possible:

```yaml
x-ae-operationResolver:
  name: core.asyncapi.operation
x-ae-executor:
  name: kafka.asyncapi
```

## Custom Extensions

Use project namespaces such as:

```text
x-company-*
x-team-*
x-product-*
```

Use the `arazzo-exec-extensions` skill for authoring repo-local extensions, custom operation resolvers, entry points, validators, resources, auth providers, expression namespaces, or event processors.
