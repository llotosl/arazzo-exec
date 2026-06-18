# arazzo-exec CLI

`arazzo-exec` is a thin CLI over the SDK. It uses the same parser, registry, validation pipeline, runner, events, security policy, and extension loading model as library users.

## Commands

```bash
arazzo-exec doctor
arazzo-exec extensions
arazzo-exec validate <workflow.arazzo.yaml>
arazzo-exec list-workflows <workflow.arazzo.yaml>
arazzo-exec inspect <workflow.arazzo.yaml> [--workflow <workflowId>]
arazzo-exec env-check <workflow.arazzo.yaml>
arazzo-exec run <workflow.arazzo.yaml> [options]
arazzo-exec events <events.jsonl> [options]
```

## Run

```bash
arazzo-exec run workflow.arazzo.yaml \
  --workflow happyPath \
  --input inputs/happy-path.yaml \
  --base-url http://127.0.0.1:8000
```

Options:

```text
--workflow <workflowId>       Workflow to run. Defaults to the first workflow.
--input <file>                YAML/JSON object with workflow inputs.
--runtime-json <json>         Additional runtime config as a JSON object.
--base-url <url>              Shortcut for runtime.baseUrl.
--parallel                    Run independent DAG steps concurrently.
--events-jsonl <file>         Write typed execution events as JSONL.
```

Security options:

```text
--dry-run                     Resolve/validate side-effecting steps without performing HTTP/job effects where supported.
--allow-host <host>           Allow HTTP host. Repeatable. Supports patterns such as *.example.com.
--deny-host <host>            Deny HTTP host. Repeatable.
--allow-method <method>       Allow HTTP method. Repeatable.
--deny-private-network        Deny localhost/private/link-local HTTP targets.
--no-localhost                Deny localhost HTTP targets.
--no-file-sources             Disable local file sourceDescription loading.
--no-remote-sources           Disable remote sourceDescription loading.
--no-job-execution            Disable local x-ae-job execution.
--max-response-bytes <int>    Maximum HTTP/source response size in bytes.
```

Extension loading options:

```text
--extension MODULE:OBJECT     Load a custom ArazzoExtension class, instance, or factory. Repeatable.
--discover-extensions         Load installed Python entry points from arazzo_exec.extensions.
--kafka                       Register Kafka AsyncAPI executor in addition to default extensions.
```

Example with a custom extension and events:

```bash
arazzo-exec run workflow.arazzo.yaml \
  --workflow happyPath \
  --input inputs/happy-path.yaml \
  --extension my_company.arazzo:CompanyExtension \
  --events-jsonl reports/events.jsonl
```

Example with Kafka:

```bash
arazzo-exec run workflow.arazzo.yaml \
  --workflow kafkaFlow \
  --kafka \
  --events-jsonl reports/kafka-events.jsonl
```

## Validate

```bash
arazzo-exec validate workflow.arazzo.yaml
```

`validate` checks the executable profile, not only raw YAML structure:

- document structure;
- reserved and unknown `x-*` keys according to extension policy;
- executor resolution;
- decorator/assertion/output mapper resolution;
- source references;
- nested workflow references;
- explicit `dependsOn` references;
- implicit dependencies from `$steps.*` expressions;
- dependency cycles;
- extension-specific validators;
- env references.

Use custom extension flags with validation when the document uses external extensions:

```bash
arazzo-exec validate workflow.arazzo.yaml \
  --extension my_company.arazzo:CompanyExtension
```

## Inspect

```bash
arazzo-exec inspect workflow.arazzo.yaml --workflow happyPath
```

`inspect` prints execution-plan information, operation resolution, selected executors, selectors, and dependency information. It is the fastest way to debug executor ambiguity.

For example, operation resolver and executor choices can be made explicit:

```yaml
x-ae-operationResolver:
  name: core.asyncapi.operation
x-ae-executor:
  name: kafka.asyncapi
```

Then inspect should show both the resolved operation kind and the selected executor.

## Env check

```bash
arazzo-exec env-check workflow.arazzo.yaml
```

The env collector finds fields ending in `Env`, including nested objects such as:

```text
bearerEnv
apiKeyEnv
headerEnv
passwordEnv
dsnEnv
bootstrapServersEnv
```

Use this before `run` to fail fast when required secrets or connection variables are missing.

## Extensions

```bash
arazzo-exec extensions
arazzo-exec extensions --kafka
arazzo-exec extensions --extension my_company.arazzo:CompanyExtension
arazzo-exec extensions --discover-extensions
```

This command lists registered extension manifests and extension points. It is useful for confirming that a custom package is being loaded and that its executor names are stable.

## Events

```bash
arazzo-exec events reports/events.jsonl
arazzo-exec events reports/events.jsonl --count-by-type
arazzo-exec events reports/events.jsonl --errors
arazzo-exec events reports/events.jsonl --type step.failed
arazzo-exec events reports/events.jsonl --step createInvoice
arazzo-exec events reports/events.jsonl --format json
```

The event log is JSONL. Events are redacted before they reach sinks according to the configured redaction policy.

## Exit codes

Current convention:

```text
0  success
1  validation/execution command completed with failed result
2  CLI usage or unhandled SDK error
```

Use `--events-jsonl` together with non-zero exit codes to inspect why a run failed.
