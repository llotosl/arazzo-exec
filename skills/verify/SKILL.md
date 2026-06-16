---
name: verify
description: Run dev-spec validation, Schemathesis, and Arazzo workflow execution for a local feature pack.
---

Use this skill when the user wants to verify a dev-spec feature pack.

Recommended sequence:

```bash
{{DEV_SPEC_RUN}} validate .feature-checks/<feature>
{{DEV_SPEC_RUN}} schemathesis .feature-checks/<feature> --base-url http://127.0.0.1:8000
{{DEV_SPEC_RUN}} run .feature-checks/<feature> --input .feature-checks/<feature>/inputs/happy-path.yaml --base-url http://127.0.0.1:8000
```

If Redpanda is needed:

```bash
docker compose -f .feature-checks/<feature>/infra/redpanda.compose.yaml up -d
export DEV_SPEC_REDPANDA_BOOTSTRAP_SERVERS=localhost:19092
```

If DB probes are present, require the env var configured by `x-devspec-runtime.database.dsnEnv` or by step-level `x-devspec-db.dsnEnv`; the default is `DEV_SPEC_DATABASE_URL`.
If Temporal steps are present, ensure the workflow/activity import references in `x-devspec-temporal` are real.
