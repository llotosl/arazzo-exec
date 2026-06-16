# dev-spec

Arazzo-first local executable feature specifications for AI-assisted Python backend development.

This toolkit is intentionally local-first. It creates `.feature-checks/<feature>/` packs that are not wired into CI by default.

## Final stack

- Arazzo 1.1 as the executable workflow source of truth.
- OpenAPI feature slices for changed REST functionality.
- AsyncAPI feature slices for Redpanda/Kafka-compatible events.
- Redocly CLI for validating OpenAPI, AsyncAPI, and Arazzo.
- Schemathesis for OpenAPI generative smoke checks.
- Python CLI executor for local workflow execution.
- Redpanda for lightweight local Kafka-compatible runtime.
- Testcontainers as optional local infrastructure helper layer.
- Temporal Python SDK testing primitives through `x-devspec-temporal` extensions.
- DB and periodic job verification through `x-devspec-db` and `x-devspec-job` extensions.

Hurl is intentionally not used in this profile.

## Run with uvx from a local checkout

```bash
uvx --from ./dev-spec devspec doctor
```

## Install skills into a repository

```bash
uvx --from ./dev-spec devspec install \
  --repo-root /path/to/repo \
  --agent both \
  --short-install-command \
  --run-command "uvx --from /absolute/path/to/dev-spec devspec"
```

## Create a feature pack

```bash
uvx --from ./dev-spec devspec init \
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

## Validate contracts

```bash
uvx --from ./dev-spec devspec validate /path/to/repo/.feature-checks/inv-417-retry-invoice-charge
```

## Run full local workflow

```bash
uvx --from ./dev-spec devspec run \
  /path/to/repo/.feature-checks/inv-417-retry-invoice-charge \
  --input /path/to/repo/.feature-checks/inv-417-retry-invoice-charge/inputs/happy-path.yaml \
  --base-url http://127.0.0.1:8000
```

## Redocly

The validator uses a global `redocly` command when available; otherwise it falls back to `npx --yes @redocly/cli@${DEV_SPEC_REDOCLY_VERSION:-latest}`. Current Redocly versions may validate OpenAPI and AsyncAPI successfully while not yet recognizing Arazzo 1.1 with native AsyncAPI; in that case dev-spec falls back to its own Arazzo 1.1 structural validation and reports the fallback explicitly.

## Notes

- Redpanda is used as a lightweight local Kafka-compatible runtime; AsyncAPI still uses `protocol: kafka`.
- Temporal, DB, jobs, and Testcontainers are represented as `x-devspec-*` Arazzo extensions.
- Generic Arazzo tools can still read the standard Arazzo/OpenAPI/AsyncAPI parts; the custom executor is required for `x-devspec-*` steps.

## Temporal result assertions

Every `x-devspec-temporal` step stores its returned value in `$temporal.result`.
Prefer returning JSON-serializable dictionaries or Pydantic models from Temporal workflows/activities.
Pydantic models are converted with `model_dump()`.

Recommended assertion style:

```yaml
x-devspec-successCriteria:
  - actual: $temporal.result.status
    equals: charged
  - actual: $temporal.result.providerReference
    matches: '^cap_[0-9]+$'
x-devspec-outputs:
  providerReference: $temporal.result.providerReference
```

JSON Pointer is also supported:

```yaml
x-devspec-outputs:
  providerReference: $temporal.result#/providerReference
```

Workflow steps may register real activities:

```yaml
x-devspec-temporal:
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

## DB probe address

DB probes use a DSN. By default the executor reads it from `DEV_SPEC_DATABASE_URL`.
The env var name is configured in `workflows/feature.arazzo.yaml`:

```yaml
x-devspec-runtime:
  database:
    kind: postgres
    dsnEnv: DEV_SPEC_DATABASE_URL
```

You can override it for a single DB step:

```yaml
x-devspec-db:
  action: queryOne
  dsnEnv: BILLING_DATABASE_URL
  sql: |
    SELECT status
    FROM invoice_charge_attempts
    WHERE attempt_id = :attemptId
```

Supported DSN forms:

```bash
export DEV_SPEC_DATABASE_URL='postgresql://user:password@localhost:5432/billing'
export DEV_SPEC_DATABASE_URL='mysql://user:password@localhost:3306/billing'
export DEV_SPEC_DATABASE_URL='mysql+pymysql://user:password@localhost:3306/billing'
```
