---
name: using-arazzo-exec
description: Use when validating, inspecting, executing, or debugging Arazzo workflows with arazzo-exec, OpenAPI, AsyncAPI, Temporal, DB, jobs, events, or runtime security.
---

# Using arazzo-exec

`arazzo-exec` runs Arazzo workflows through explicit operation resolvers, step executors, extensions, runtime config, security policy, and typed events.

## Start Here

Use `uvx` unless the repository already has a known local command:

```bash
uvx --python 3.12 --from "arazzo-exec[all]" arazzo-exec doctor
uvx --python 3.12 --from "arazzo-exec[all]" arazzo-exec extensions
```

Then discover and inspect before running:

```bash
uvx --python 3.12 --from "arazzo-exec[all]" arazzo-exec validate <workflow.arazzo.yaml>
uvx --python 3.12 --from "arazzo-exec[all]" arazzo-exec list-workflows <workflow.arazzo.yaml>
uvx --python 3.12 --from "arazzo-exec[all]" arazzo-exec inspect <workflow.arazzo.yaml> --workflow <workflowId>
uvx --python 3.12 --from "arazzo-exec[all]" arazzo-exec env-check <workflow.arazzo.yaml>
```

Prefer dry-run first:

```bash
uvx --python 3.12 --from "arazzo-exec[all]" arazzo-exec run <workflow.arazzo.yaml> \
  --workflow <workflowId> \
  --input <input.yaml> \
  --dry-run \
  --events-jsonl <events.jsonl>
```

## What To Read

- CLI workflow, command flags, extension loading, exit codes: `references/cli.md`.
- OpenAPI HTTP steps, parameters, request bodies, auth, Schemathesis: `references/openapi.md`.
- AsyncAPI in-memory and Kafka/Redpanda flows: `references/asyncapi.md`.
- Temporal workflow/activity execution: `references/temporal.md`.
- DB queries and DB assertions: `references/db.md`.
- Runtime config, security policy, jobs, events, redaction: `references/runtime-security-events.md`.
- Complete built-in extension inventory: `references/built-in-extensions.md`.

Use `arazzo-exec-extensions` when creating project-specific `x-company-*` extensions or custom source-type resolvers.

## Discovery

Look for:

```text
**/*.arazzo.yaml
**/*.arazzo.yml
**/*.arazzo.json
**/openapi*.yaml
**/openapi*.json
**/asyncapi*.yaml
**/asyncapi*.json
```

Read `sourceDescriptions`, workflow IDs, step IDs, `operationId`/`operationPath`/`channelPath`, `x-ae-*` keys, and required input files before running.

## Safety

- Run `env-check` before `run`.
- Do not print secret env values.
- Use `--dry-run` before real HTTP or job execution.
- Use `--allow-host`, `--allow-method`, `--deny-private-network`, `--no-remote-sources`, and `--no-job-execution` for untrusted workflows.
- Preserve `--events-jsonl` output when reporting failures.

## Failure Report Checklist

Include:

- workflow file and workflow ID;
- exact command and exit code;
- failing step ID;
- `inspect` output when resolver/executor selection is relevant;
- `events --errors` and useful `events --count-by-type` output;
- missing env names from `env-check`, without values.
