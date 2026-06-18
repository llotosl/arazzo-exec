# Runtime security policy

Arazzo workflows can perform real side effects: HTTP calls, message sends, job execution, DB queries, Temporal workflows, and container startup. `arazzo-exec` therefore treats security policy as a first-class runtime concept.

Security policy is applied per run. The runner derives a run-local `RuntimeServices` instance instead of mutating global state or the runner's base services.

## SDK usage

```python
from arazzo_exec import ArazzoRunner, RuntimeServices
from arazzo_exec.core.security import SecurityPolicy
from arazzo_exec.extensions import build_default_registry

services = RuntimeServices.default_local(
    security_policy=SecurityPolicy(
        dry_run=False,
        allowed_hosts=("api.company.local", "127.0.0.1"),
        allowed_methods=("GET", "POST"),
        deny_private_network=False,
        allow_job_execution=True,
    )
)

runner = ArazzoRunner.from_path(
    "workflow.arazzo.yaml",
    registry=build_default_registry(),
    services=services,
)

result = runner.run("happyPath")
```

Runtime config can override the base policy for one run:

```python
result = runner.run(
    "happyPath",
    runtime={
        "security": {
            "dryRun": True,
            "allowedHosts": ["api.company.local"],
            "allowedMethods": ["GET", "POST"],
            "denyPrivateNetwork": True,
            "allowJobExecution": False,
        }
    },
)
```

## Arazzo runtime config

```yaml
x-ae-runtime:
  security:
    dryRun: true
    allowedHosts:
      - api.company.local
      - '*.company.local'
    deniedHosts:
      - metadata.google.internal
      - 169.254.169.254
    allowedMethods:
      - GET
      - POST
    denyPrivateNetwork: true
    allowLocalhost: false
    allowFileSources: true
    allowRemoteSources: false
    allowJobExecution: false
    allowedJobCommands:
      - python
      - pytest
    maxResponseBytes: 1048576
    maxStepTimeoutMs: 30000
    redactHeaders:
      - Authorization
      - X-API-Key
      - X-Request-Secret
```

## CLI flags

```bash
arazzo-exec run workflow.arazzo.yaml \
  --workflow happyPath \
  --dry-run \
  --allow-host api.company.local \
  --deny-host metadata.google.internal \
  --allow-method GET \
  --allow-method POST \
  --deny-private-network \
  --no-localhost \
  --no-file-sources \
  --no-remote-sources \
  --no-job-execution \
  --max-response-bytes 1048576
```

## Controls

### `dryRun`

Dry-run resolves and validates steps without performing supported side effects.

Currently covered by built-in executors:

```text
OpenAPI HTTP executor
x-ae-job executor
```

Extensions should respect dry-run and emit `security.dry_run` events when they skip side effects.

### Host allow/deny lists

HTTP calls are checked before network side effects.

```yaml
allowedHosts:
  - api.company.local
  - '*.company.local'
deniedHosts:
  - metadata.google.internal
```

Deny rules should win over allow rules.

### Private network protection

```yaml
denyPrivateNetwork: true
allowLocalhost: false
```

Use this for untrusted workflow files or CI environments where workflows must not access metadata services, localhost admin endpoints, or private network resources.

### Source loading

```yaml
allowFileSources: true
allowRemoteSources: false
```

These flags affect `sourceDescriptions` loading.

Disable remote sources when workflows should only use checked-in local OpenAPI/AsyncAPI specs.

Disable file sources when running untrusted documents that should not read local files.

### Job execution

```yaml
allowJobExecution: false
allowedJobCommands:
  - python
  - pytest
```

`x-ae-job` can execute local commands. Keep it disabled for untrusted workflows.

### Response limits

```yaml
maxResponseBytes: 1048576
```

The HTTP/source loading layer can reject oversized responses.

### Timeout limits

```yaml
maxStepTimeoutMs: 30000
```

This caps step timeout controls such as `x-ae-timeout`.

## Secrets and redaction

Avoid passing raw secrets directly in workflow files. Prefer env-backed fields:

```yaml
x-ae-runtime:
  auth:
    billing:
      bearerEnv: BILLING_TOKEN
      headerEnv:
        X-Request-Secret: REQUEST_SECRET
```

Run:

```bash
arazzo-exec env-check workflow.arazzo.yaml
```

Redact event headers:

```yaml
x-ae-runtime:
  security:
    redactHeaders:
      - Authorization
      - X-API-Key
      - X-Request-Secret
```

Event sinks receive redacted events after processors run.

## Extension guidance

Custom extensions should:

- accept `SecurityPolicy` through `request.services.security_policy`;
- enforce `dryRun` where side effects are possible;
- emit `security.denied` or `security.dry_run` events when applicable;
- avoid logging raw secrets;
- use env-backed config for credentials;
- document any new side-effecting capabilities;
- register validators for dangerous or mutually exclusive options.

## Recommended defaults by environment

Local trusted development:

```yaml
security:
  dryRun: false
  allowFileSources: true
  allowRemoteSources: true
  denyPrivateNetwork: false
  allowJobExecution: true
```

CI with checked-in specs:

```yaml
security:
  dryRun: false
  allowFileSources: true
  allowRemoteSources: false
  denyPrivateNetwork: true
  allowJobExecution: false
```

Untrusted workflow inspection:

```yaml
security:
  dryRun: true
  allowFileSources: false
  allowRemoteSources: false
  denyPrivateNetwork: true
  allowJobExecution: false
```
