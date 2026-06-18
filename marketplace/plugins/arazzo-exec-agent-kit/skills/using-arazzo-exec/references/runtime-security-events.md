# Runtime, Security, Jobs, and Events

Runtime config can be declared at the Arazzo root with `x-ae-runtime` or passed at run time through SDK/CLI `--runtime-json` and `--base-url`.

## Runtime Config

```yaml
x-ae-runtime:
  parallel: true
  baseUrl: http://127.0.0.1:8000
  baseUrls:
    billing: http://127.0.0.1:8001
  auth:
    billing:
      bearerEnv: BILLING_TOKEN
      headers:
        X-Tenant: tenant-a
  database:
    dsnEnv: AE_DATABASE_URL
  kafka:
    default:
      bootstrapServersEnv: AE_KAFKA_BOOTSTRAP_SERVERS
  security:
    dryRun: true
    allowedHosts: [127.0.0.1]
    allowedMethods: [GET, POST]
    allowJobExecution: false
    allowRemoteSources: false
    redactHeaders: [Authorization, X-API-Key]
```

SDK/CLI runtime overrides root `x-ae-runtime`.

## Security Policy

Use CLI flags for quick runs:

```bash
arazzo-exec run workflow.arazzo.yaml \
  --workflow happyPath \
  --dry-run \
  --allow-host api.company.local \
  --allow-method GET \
  --allow-method POST \
  --deny-private-network \
  --no-localhost \
  --no-remote-sources \
  --no-job-execution \
  --max-response-bytes 1048576 \
  --events-jsonl events.jsonl
```

Important controls:

```text
dryRun
allowedHosts / deniedHosts
allowedMethods
denyPrivateNetwork
allowLocalhost
allowFileSources
allowRemoteSources
allowJobExecution
allowedJobCommands
maxResponseBytes
maxStepTimeoutMs
redactHeaders
```

Built-in dry-run support currently covers OpenAPI HTTP and `x-ae-job`.

## Jobs

`x-ae-job` executes local commands from the workflow directory. Keep jobs disabled for untrusted workflows.

```yaml
- stepId: runUnitTests
  x-ae-job:
    command: [python, -m, pytest, tests/unit]
    env:
      ENVIRONMENT: test
    timeoutMs: 60000
  x-ae-successCriteria:
    - actual: $job.exitCode
      equals: 0
```

Outputs/namespaces:

```text
$job.exitCode
$job.stdout
$job.stderr
```

Security denies execution when `allowJobExecution` is false, command is not in `allowedJobCommands`, or timeout exceeds `maxStepTimeoutMs`.

## Runtime Controls

```yaml
x-ae-timeout:
  milliseconds: 30000
x-ae-retry:
  limit: 2
  delayMs: 250
x-ae-assert:
  - actual: $response.statusCode
    equals: 200
x-ae-successCriteria:
  - condition: $response.statusCode < 500
x-ae-outputs:
  id: $response.body.id
```

`x-ae-timeout` accepts `milliseconds` or `seconds`. `x-ae-retry.limit` is retry count, so total attempts are `limit + 1`.

## Events

Always preserve event logs for debugging:

```bash
arazzo-exec run workflow.arazzo.yaml --workflow happyPath --events-jsonl events.jsonl
arazzo-exec events events.jsonl --count-by-type
arazzo-exec events events.jsonl --errors
arazzo-exec events events.jsonl --step createInvoice
```

Common event types:

```text
run.started / run.completed / run.failed
workflow.started / workflow.completed / workflow.failed
step.scheduled / step.started / step.completed / step.failed / step.retrying / step.skipped
operation.resolution.started / operation.resolved / operation.resolution.failed
executor.selected
assertion.started / assertion.passed / assertion.failed
http.request / http.response
asyncapi.message.sent / asyncapi.message.received
extension.started / extension.completed / extension.failed
resource.started / resource.stopped / resource.failed
security.denied / security.dry_run
env.missing
db.query.started / db.query.completed / db.assertion.failed
kafka.message.sent / kafka.message.received
temporal.workflow.completed
```

Events are redacted before sinks receive them. Do not emit raw tokens, cookies, passwords, DSNs, or private keys from custom extensions.
