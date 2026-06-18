# Custom extension example

This example registers a repository-local `x-company-check` step executor.

Run with an explicit extension reference:

```bash
PYTHONPATH=. arazzo-exec validate specs/workflow.arazzo.yaml \
  --extension example_company_arazzo_ext:CompanyChecksExtension

PYTHONPATH=. arazzo-exec run specs/workflow.arazzo.yaml \
  --workflow customExtensionFlow \
  --input specs/input.yaml \
  --extension example_company_arazzo_ext:CompanyChecksExtension \
  --events-jsonl events.jsonl
```

For reusable packages, expose the extension via the `arazzo_exec.extensions` entry point group and run with `--discover-extensions`.
