# Events and logs

`arazzo-exec` emits typed execution events for SDK consumers, CLI output, JSONL logs, debugging, and future OpenTelemetry integration.

Events are part of the public runtime model. They are not free-form log strings.

## Event flow

```text
ExecutionEvent -> EventProcessor(s) -> EventSink(s)
```

Processors can redact or enrich events. Sinks can store or display them.

Built-in pieces:

```text
EventBus
EventSink
EventRecorder
JsonlEventSink
JsonlEventLog
EventReader
RedactionEventProcessor
NullEventSink
```

## Runtime event type

Core event constants are exposed through `CoreEventType`, but `ExecutionEvent.type` is a `str` so extensions can add their own event types without changing core.

```python
from enum import StrEnum


class CompanyEventType(StrEnum):
    CHECK_STARTED = "company.check.started"
    CHECK_COMPLETED = "company.check.completed"
```

## Core event types

Common core events include:

```text
run.started
run.completed
run.failed

workflow.started
workflow.completed
workflow.failed

step.scheduled
step.started
step.completed
step.failed
step.retrying
step.skipped

operation.resolution.started
operation.resolved
operation.resolution.failed

executor.selected

action.selected
action.goto
action.retry
action.end

assertion.started
assertion.passed
assertion.failed

http.request
http.response

asyncapi.message.sent
asyncapi.message.received

extension.started
extension.completed
extension.failed

resource.started
resource.stopped
resource.failed

security.denied
security.dry_run

env.missing
```

Extensions may emit additional names such as:

```text
db.query.started
db.query.completed
db.assertion.failed
kafka.message.sent
temporal.workflow.completed
company.check.completed
```

## Event shape

An event contains:

```text
id
run_id
parent_id
type
severity
timestamp
workflow_id
step_id
attempt
payload
error
tags
```

Payloads are typed dataclasses in memory. JSONL serialization stores payloads as ordinary JSON objects.

## SDK usage

Every `WorkflowResult` carries events recorded by its runner:

```python
result = runner.run("happyPath")
reader = result.event_reader()

print(reader.count_by_type())
print(reader.failed_steps())
print(reader.timeline())
```

Filter by type or step:

```python
failed = reader.by_type("step.failed")
create_invoice_events = reader.by_step("createInvoice")
errors = reader.errors()
```

## Custom event sink

```python
from dataclasses import dataclass

from arazzo_exec.core.events import EventSink, ExecutionEvent


@dataclass(slots=True)
class MyEventSink(EventSink):
    async def emit(self, event: ExecutionEvent) -> None:
        print(event.type, event.workflow_id, event.step_id)
```

Use it with `RuntimeServices`:

```python
from arazzo_exec import ArazzoRunner, EventBus, RuntimeServices
from arazzo_exec.extensions import build_default_registry

services = RuntimeServices.default_local(
    event_bus=EventBus(sinks=(MyEventSink(),)),
)

runner = ArazzoRunner.from_path(
    "workflow.arazzo.yaml",
    registry=build_default_registry(),
    services=services,
)

result = runner.run("happyPath")
```

The runner automatically attaches its internal `EventRecorder` to the provided bus without mutating global state.

## JSONL event logs

CLI:

```bash
arazzo-exec run workflow.arazzo.yaml \
  --workflow happyPath \
  --events-jsonl reports/events.jsonl
```

Read with CLI:

```bash
arazzo-exec events reports/events.jsonl --count-by-type
arazzo-exec events reports/events.jsonl --errors
arazzo-exec events reports/events.jsonl --type step.failed
arazzo-exec events reports/events.jsonl --step createInvoice
arazzo-exec events reports/events.jsonl --format json
```

Read with SDK:

```python
from arazzo_exec import JsonlEventLog

reader = JsonlEventLog.read("reports/events.jsonl")
print(reader.count_by_type())
print(reader.errors())
```

## Redaction

Events should not leak secrets.

Redaction happens before events reach sinks:

```text
raw event -> RedactionEventProcessor -> sinks
```

By default, sensitive headers such as `Authorization` are redacted. Runtime security policy can add custom headers:

```yaml
x-ae-runtime:
  security:
    redactHeaders:
      - Authorization
      - X-API-Key
      - X-Request-Secret
```

Extensions that emit payloads containing secrets should either:

1. use core `SecretValue` / redaction utilities; or
2. register their own `EventProcessor`; or
3. emit only derived/safe metadata.

Do not put raw tokens, passwords, DSNs, cookies, or private key material into event payloads.

## Future span mapping

The event model is intentionally compatible with future OpenTelemetry export:

- `run_id` can become trace ID context;
- workflow and step events can become spans;
- `parent_id` can encode event/span relationships;
- payload dataclasses can become span attributes after redaction.

OpenTelemetry support should be implemented as an `EventSink`, not as logic inside the runner.
