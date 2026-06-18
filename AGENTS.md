# Agent instructions

Use the repository's existing SDD/planning process for requirements, designs, and implementation plans. This repository does not provide a `devspec` planning CLI.

Use `arazzo-exec` directly for executable Arazzo workflow checks.

Recommended flow:

```bash
arazzo-exec doctor
arazzo-exec extensions
arazzo-exec validate <workflow.arazzo.yaml>
arazzo-exec list-workflows <workflow.arazzo.yaml>
arazzo-exec inspect <workflow.arazzo.yaml> --workflow <workflowId>
arazzo-exec env-check <workflow.arazzo.yaml>
arazzo-exec run <workflow.arazzo.yaml> --workflow <workflowId> --input <input.yaml> --events-jsonl <events.jsonl>
arazzo-exec events <events.jsonl> --errors
```

For repo-local custom extensions:

```bash
PYTHONPATH=. arazzo-exec run <workflow.arazzo.yaml> \
  --workflow <workflowId> \
  --input <input.yaml> \
  --extension tools.arazzo_ext:ProjectArazzoExtension \
  --events-jsonl <events.jsonl>
```

Use `--discover-extensions` for installed packages that expose the `arazzo_exec.extensions` entry point group.

Use `x-ae-operationResolver.name` to explicitly choose how operation references are resolved, and `x-ae-executor.name` to explicitly choose how the resolved operation is executed.

Safety:

- run `env-check` before `run`;
- never print secret environment variable values;
- prefer `--dry-run` before real HTTP execution;
- use `--allow-host`, `--allow-method`, and related security flags for real network calls;
- preserve JSONL event logs for debugging.
