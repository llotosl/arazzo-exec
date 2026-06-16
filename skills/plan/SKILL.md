---
name: plan
description: Create or update a local Arazzo-first dev-spec feature pack with OpenAPI and AsyncAPI feature slices.
---

Use this skill after brainstorming.

Create a local feature pack with:

```bash
{{DEV_SPEC_RUN}} init \
  --repo-root . \
  --feature-id <FEATURE-ID> \
  --title "<FEATURE TITLE>" \
  --service <SERVICE> \
  --stack fastapi \
  --database postgres \
  --include-redpanda \
  --include-temporal \
  --include-job \
  --base-url http://127.0.0.1:8000
```

Then edit these files to match the actual feature:

- `.feature-checks/<feature>/contracts/openapi.feature.yaml`
- `.feature-checks/<feature>/contracts/asyncapi.feature.yaml`
- `.feature-checks/<feature>/workflows/feature.arazzo.yaml`
- `.feature-checks/<feature>/inputs/*.yaml`

Rules:

- Do not create Hurl files.
- The Arazzo file is the executable plan.
- Use standard Arazzo OpenAPI steps for HTTP.
- Use standard Arazzo AsyncAPI `send`/`receive` steps for Redpanda/Kafka-compatible messages.
- Use `x-devspec-temporal` for workflow/activity execution.
- Use `x-devspec-db` for SQL probes.
- Use `x-devspec-job` for periodic job entrypoints.
- Keep everything inside `.feature-checks/<feature>/`.
