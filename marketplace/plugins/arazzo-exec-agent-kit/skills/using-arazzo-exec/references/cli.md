# CLI Reference

Use the `uvx` form by default:

```bash
uvx --python 3.12 --from "arazzo-exec[all]" arazzo-exec <command>
```

Use a local checkout while developing the package:

```bash
uvx --python 3.12 --from "$PWD/packages/arazzo-exec[all]" arazzo-exec <command>
```

## Command Sequence

```bash
arazzo-exec doctor
arazzo-exec extensions
arazzo-exec validate workflow.arazzo.yaml
arazzo-exec list-workflows workflow.arazzo.yaml
arazzo-exec inspect workflow.arazzo.yaml --workflow happyPath
arazzo-exec env-check workflow.arazzo.yaml
arazzo-exec run workflow.arazzo.yaml --workflow happyPath --input input.yaml --events-jsonl events.jsonl
arazzo-exec events events.jsonl --errors
```

`validate` checks executable-profile behavior: source references, resolver/executor selection, decorators, assertions, output mappers, nested workflows, `dependsOn`, implicit `$steps.*` dependencies, cycles, extension validators, and env references.

`inspect` prints execution plan, operation resolver, operation kind, source, executor, selector, and dependencies. Use it before debugging ambiguous executors.

`env-check` reports missing env variable names for fields ending in `Env`, such as `bearerEnv`, `apiKeyEnv`, `headerEnv`, `dsnEnv`, `passwordEnv`, and `bootstrapServersEnv`.

## Run Options

```text
--workflow <workflowId>
--input <file>
--runtime-json <json>
--base-url <url>
--parallel
--events-jsonl <file>
```

Security:

```text
--dry-run
--allow-host <host>
--deny-host <host>
--allow-method <method>
--deny-private-network
--no-localhost
--no-file-sources
--no-remote-sources
--no-job-execution
--max-response-bytes <int>
```

Extension loading:

```text
--extension MODULE:OBJECT
--discover-extensions
--kafka
```

## Custom Extension Loading

Repo-local:

```bash
PYTHONPATH=. arazzo-exec validate workflow.arazzo.yaml \
  --extension tools.arazzo_ext:ProjectArazzoExtension

PYTHONPATH=. arazzo-exec run workflow.arazzo.yaml \
  --workflow happyPath \
  --input input.yaml \
  --extension tools.arazzo_ext:ProjectArazzoExtension \
  --events-jsonl events.jsonl
```

Installed package entry points:

```bash
arazzo-exec run workflow.arazzo.yaml \
  --workflow happyPath \
  --input input.yaml \
  --discover-extensions \
  --events-jsonl events.jsonl
```

## Events CLI

```bash
arazzo-exec events events.jsonl --count-by-type
arazzo-exec events events.jsonl --errors
arazzo-exec events events.jsonl --type step.failed
arazzo-exec events events.jsonl --step createInvoice
arazzo-exec events events.jsonl --format json
```

## Exit Codes

```text
0  success
1  validation/execution command completed with failed result
2  CLI usage or unhandled SDK error
```
