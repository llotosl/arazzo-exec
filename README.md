# devspec and arazzo-exec

Local executable feature specifications for backend development.

This repository is split into two Python packages:

- `arazzo-exec`: a standalone Arazzo execution library, SDK, and CLI.
- `devspec`: a Spec Driven Development layer for local feature packs and AI-agent workflows, built on top of `arazzo-exec`.

The project is intentionally local-first. It creates reproducible `.feature-checks/<feature>/` packs that are not wired into CI by default.

Hurl is intentionally not used in this profile.

## Packages

### `arazzo-exec`

`arazzo-exec` is independent from devspec and AI-agent harnesses. It executes Arazzo workflows and supports local verification extensions.

Package identity:

- Distribution: `arazzo-exec`
- Import package: `arazzo_exec`
- CLI: `arazzo-exec`

Core responsibilities:

- Load and run Arazzo workflows.
- Execute standard HTTP/OpenAPI workflow steps.
- Validate OpenAPI, AsyncAPI, and Arazzo documents with Redocly where supported.
- Fall back to built-in Arazzo 1.1 structural validation when Redocly cannot validate the Arazzo document.
- Run Schemathesis as an optional OpenAPI smoke layer.
- Provide optional local verification extensions for Temporal, DB probes, jobs, Redpanda/Kafka-compatible events, and containers.

Extension keys use the `x-ae-*` namespace:

- `x-ae-temporal`
- `x-ae-db`
- `x-ae-job`
- `x-ae-runtime`
- `x-ae-successCriteria`
- `x-ae-outputs`

### `devspec`

`devspec` is the SDD package. It owns the agent-facing workflow, generated feature-pack structure, skills, and local conventions.

Package identity:

- Distribution: `devspec`
- Import package: `devspec`
- CLI: `devspec`

Core responsibilities:

- Create `.feature-checks/<feature>/` packs.
- Install Claude/Codex skills into a target repository.
- Generate Arazzo/OpenAPI/AsyncAPI feature slices.
- Keep checks local unless explicitly promoted.
- Run the devspec verification policy: `validate -> schemathesis -> run`.

`devspec` depends on `arazzo-exec[all]` so the agent-facing CLI has the runtime capabilities needed by generated feature packs.

## Feature Pack Source of Truth

A generated feature pack uses:

```text
.feature-checks/<feature-slug>/
  README.md
  redocly.yaml
  contracts/
    openapi.feature.yaml
    asyncapi.feature.yaml
  workflows/
    feature.arazzo.yaml
  inputs/
    happy-path.yaml
  infra/
    redpanda.compose.yaml
  probes/
    db/
      assert_charge_attempt_created.sql
  support/
    devspec_hooks.py
  reports/
    .gitignore
```

Primary source-of-truth files:

- `contracts/openapi.feature.yaml`
- `contracts/asyncapi.feature.yaml`
- `workflows/feature.arazzo.yaml`
- `inputs/*.yaml`

`plan.yaml` is not required and is not the primary source of truth. The Arazzo workflow is the executable plan.

## Local Workspace Usage

Run devspec from the repository root:

```bash
uv run devspec doctor
```

Run standalone Arazzo tooling from the repository root:

```bash
uv run arazzo-exec doctor
```

Install skills into a repository:

```bash
uv run devspec install \
  --repo-root /path/to/repo \
  --agent both \
  --short-install-command \
  --run-command "uv run devspec"
```

Create a feature pack:

```bash
uv run devspec init \
  --repo-root /path/to/repo \
  --feature-id INV-417 \
  --title "Retry invoice charge" \
  --service billing-api \
  --stack fastapi \
  --database postgres \
  --include-redpanda \
  --include-temporal \
  --include-job \
  --base-url http://127.0.0.1:8000
```

Validate contracts:

```bash
uv run devspec validate /path/to/repo/.feature-checks/inv-417-retry-invoice-charge
```

Run the full devspec policy:

```bash
uv run devspec run \
  /path/to/repo/.feature-checks/inv-417-retry-invoice-charge \
  --input /path/to/repo/.feature-checks/inv-417-retry-invoice-charge/inputs/happy-path.yaml \
  --base-url http://127.0.0.1:8000
```

Run the Arazzo workflow directly without the devspec policy pipeline:

```bash
uv run arazzo-exec run \
  /path/to/repo/.feature-checks/inv-417-retry-invoice-charge \
  --input /path/to/repo/.feature-checks/inv-417-retry-invoice-charge/inputs/happy-path.yaml \
  --base-url http://127.0.0.1:8000
```

## uvx Usage

After the packages are installed from a resolvable package source, use `uvx`:

```bash
uvx devspec doctor
uvx arazzo-exec doctor
```

For feature-pack commands:

```bash
uvx devspec init --repo-root /path/to/repo --feature-id INV-417 --title "Retry invoice charge" --service billing-api
uvx devspec run /path/to/repo/.feature-checks/inv-417-retry-invoice-charge --input /path/to/repo/.feature-checks/inv-417-retry-invoice-charge/inputs/happy-path.yaml --base-url http://127.0.0.1:8000
```

## Redocly and Schemathesis

Validation uses a global `redocly` command when available. Otherwise it falls back to `npx --yes @redocly/cli@${DEV_SPEC_REDOCLY_VERSION:-latest}`.

Current Redocly versions may validate OpenAPI and AsyncAPI successfully while not yet recognizing Arazzo 1.1 with native AsyncAPI. In that case `arazzo-exec` falls back to its own Arazzo 1.1 structural validation and reports the fallback explicitly.

Schemathesis is available through `arazzo-exec`, but the rule that it must run before the full workflow belongs to `devspec`.

## Runtime Notes

- Redpanda is used as a lightweight local Kafka-compatible runtime; AsyncAPI still uses `protocol: kafka`.
- Temporal, DB, jobs, Redpanda, and Testcontainers are represented through `x-ae-*` Arazzo extensions.
- Generic Arazzo tools can still read the standard Arazzo/OpenAPI/AsyncAPI parts.
- The `arazzo-exec` SDK/CLI is required for `x-ae-*` extension steps.

## Temporal Result Assertions

Every `x-ae-temporal` step stores its returned value in `$temporal.result`.
Prefer returning JSON-serializable dictionaries or Pydantic models from Temporal workflows/activities.
Pydantic models are converted with `model_dump()`.

Recommended assertion style:

```yaml
x-ae-successCriteria:
  - actual: $temporal.result.status
    equals: charged
  - actual: $temporal.result.providerReference
    matches: '^cap_[0-9]+$'
x-ae-outputs:
  providerReference: $temporal.result.providerReference
```

JSON Pointer is also supported:

```yaml
x-ae-outputs:
  providerReference: $temporal.result#/providerReference
```

Workflow steps may register real activities:

```yaml
x-ae-temporal:
  action: runWorkflow
  workflow: your_project.billing.workflows:ChargeInvoiceWorkflow
  activities:
    - your_project.billing.activities:authorize_payment
    - your_project.billing.activities:capture_payment
  taskQueue: billing-charge-test
  workflowId: charge-inv-1001-attempt-1001
  input:
    invoiceId: $inputs.invoiceId
    attemptId: $steps.retryCharge.outputs.attemptId
```

## DB Probe Address

DB probes use a DSN. By default the executor reads it from `AE_DATABASE_URL`.
The env var name is configured in `workflows/feature.arazzo.yaml`:

```yaml
x-ae-runtime:
  database:
    kind: postgres
    dsnEnv: AE_DATABASE_URL
```

You can override it for a single DB step:

```yaml
x-ae-db:
  action: queryOne
  dsnEnv: BILLING_DATABASE_URL
  sql: |
    SELECT status
    FROM invoice_charge_attempts
    WHERE attempt_id = :attemptId
```

Supported DSN forms:

```bash
export AE_DATABASE_URL='postgresql://user:password@localhost:5432/billing'
export AE_DATABASE_URL='mysql://user:password@localhost:3306/billing'
export AE_DATABASE_URL='mysql+pymysql://user:password@localhost:3306/billing'
```
