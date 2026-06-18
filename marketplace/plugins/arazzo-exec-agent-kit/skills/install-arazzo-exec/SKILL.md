---
name: install-arazzo-exec
description: Use when a repository needs arazzo-exec made available for executable Arazzo workflow checks, especially through uvx or local package sources.
---

# Install arazzo-exec

Use this skill to make `arazzo-exec` runnable without changing the target repository unless the user explicitly asks for committed dependency changes.

## Boundary

Do not create planning artifacts, feature-pack layouts, CI jobs, or repository dependencies unless the user explicitly asks. This skill only enables the `arazzo-exec` CLI and adds lightweight repository guidance when useful.

## uvx-first checks

Check the runner first:

```bash
uvx --version
```

Check the published package path:

```bash
uvx --python 3.12 --from "arazzo-exec[all]" arazzo-exec doctor
uvx --python 3.12 --from "arazzo-exec[all]" arazzo-exec extensions
```

Use `--python 3.12` or another Python `>=3.11` when the machine default Python is too old.

For local development against this repository checkout, run from the repository root:

```bash
uvx --python 3.12 --from "$PWD/packages/arazzo-exec[all]" arazzo-exec doctor
uvx --python 3.12 --from "$PWD/packages/arazzo-exec[all]" arazzo-exec extensions
```

If sandboxed `uvx` cannot access the global uv cache, rerun with a writable cache directory or request escalation:

```bash
UV_CACHE_DIR=/private/tmp/uv-cache-arazzo-exec \
  uvx --python 3.12 --from "arazzo-exec[all]" arazzo-exec doctor
```

## Repository guidance snippet

Add this only when the user wants repository-local agent instructions:

```md
## arazzo-exec executable workflow checks

Use `arazzo-exec` for executable Arazzo workflow validation and execution.

Default command prefix:

```bash
uvx --python 3.12 --from "arazzo-exec[all]" arazzo-exec
```

Recommended sequence:

```bash
uvx --python 3.12 --from "arazzo-exec[all]" arazzo-exec doctor
uvx --python 3.12 --from "arazzo-exec[all]" arazzo-exec extensions
uvx --python 3.12 --from "arazzo-exec[all]" arazzo-exec validate <workflow.arazzo.yaml>
uvx --python 3.12 --from "arazzo-exec[all]" arazzo-exec list-workflows <workflow.arazzo.yaml>
uvx --python 3.12 --from "arazzo-exec[all]" arazzo-exec inspect <workflow.arazzo.yaml> --workflow <workflowId>
uvx --python 3.12 --from "arazzo-exec[all]" arazzo-exec env-check <workflow.arazzo.yaml>
uvx --python 3.12 --from "arazzo-exec[all]" arazzo-exec run <workflow.arazzo.yaml> --workflow <workflowId> --input <input.yaml> --dry-run --events-jsonl <events.jsonl>
uvx --python 3.12 --from "arazzo-exec[all]" arazzo-exec events <events.jsonl> --errors
```

Run `env-check` before `run`. Prefer `--dry-run`, `--allow-host`, and `--allow-method` before real network calls. Do not print secret values.
```

## When a dependency is explicitly requested

If the user wants the target repository to depend on `arazzo-exec`, follow that repository's package manager and lockfile policy. Prefer `arazzo-exec[all]` for full CLI, Schemathesis, DB, Temporal, Kafka, and Testcontainers support.

## Verification

After enabling access, run:

```bash
uvx --python 3.12 --from "arazzo-exec[all]" arazzo-exec doctor
uvx --python 3.12 --from "arazzo-exec[all]" arazzo-exec extensions
```
