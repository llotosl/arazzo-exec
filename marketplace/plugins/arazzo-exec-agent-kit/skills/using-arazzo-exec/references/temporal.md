# Temporal Workflows and Activities

`x-ae-temporal` runs Temporal Python SDK tests through `temporalio.testing`. It requires `arazzo-exec[temporal]` or `[all]`.

## Workflow

```yaml
- stepId: runChargeWorkflow
  x-ae-temporal:
    action: runWorkflow
    workflow: billing.temporal.workflows:ChargeInvoiceWorkflow
    activities:
      - billing.temporal.activities:authorize_payment
      - billing.temporal.activities:capture_payment
      - billing.temporal.activities:persist_charge_result
    taskQueue: billing-charge-test
    workflowId: charge-{$inputs.invoiceId}
    input:
      invoiceId: $inputs.invoiceId
      amountCents: $inputs.amountCents
    timeoutMs: 30000
  x-ae-successCriteria:
    - actual: $temporal.result.status
      equals: charged
  x-ae-outputs:
    providerReference: $temporal.result.providerReference
```

## Activity

```yaml
- stepId: authorizePayment
  x-ae-temporal:
    action: runActivity
    activity: billing.temporal.activities:authorize_payment
    args:
      - invoiceId: $inputs.invoiceId
        amountCents: $inputs.amountCents
    timeoutMs: 10000
```

If `args` is omitted, the executor passes one argument: the evaluated `input` object.

## Fields

```text
action       runWorkflow | runActivity; inferred from workflow/activity when omitted
workflow     module:attribute workflow class reference
activity     module:attribute activity function reference
activities   module:attribute activity references registered for a workflow worker
taskQueue    default arazzo-temporal-test
workflowId   default arazzo-workflow
args         list of positional args
input        object passed as one positional arg when args is absent
timeoutMs    default 30000
```

Workflow results are normalized to plain JSON-ish values. Pydantic models use `model_dump`; objects with `__dict__` become dictionaries.

## Namespaces and Events

Results are available as:

```text
$temporal.result
$steps.<stepId>.outputs.result
```

Events include:

```text
temporal.workflow.started
temporal.workflow.completed
temporal.activity.started
temporal.activity.completed
```

## Validation and Imports

Use `module:attribute` references. Run with a working `PYTHONPATH` when the workflow/activity modules live in the target repository:

```bash
PYTHONPATH=src arazzo-exec run workflow.arazzo.yaml \
  --workflow temporalFlow \
  --input input.yaml \
  --events-jsonl events.jsonl
```
