# OpenAPI HTTP Workflows

OpenAPI support resolves Arazzo `operationId` or `operationPath` into `openapi.http`, then executes it with the built-in HTTP executor.

## Source and Step

```yaml
sourceDescriptions:
  - name: billing
    type: openapi
    url: ./openapi.yaml

workflows:
  - workflowId: createInvoiceFlow
    inputs:
      type: object
      required: [customerId, amountCents]
      properties:
        customerId: {type: string}
        amountCents: {type: integer}
    steps:
      - stepId: createInvoice
        operationId: $sourceDescriptions.billing.createInvoice
        parameters:
          - name: X-Tenant
            in: header
            value: tenant-a
        requestBody:
          contentType: application/json
          payload:
            customerId: $inputs.customerId
            amountCents: $inputs.amountCents
        x-ae-successCriteria:
          - condition: $response.statusCode == 201
        x-ae-outputs:
          invoiceId: $response.body.id
```

## References

```yaml
operationId: $sourceDescriptions.billing.createInvoice
operationPath: $sourceDescriptions.billing#/paths/~1invoices/post
operationPath: "#/paths/~1invoices/post"  # only when source is unambiguous
```

Use `x-ae-source: billing` if the document has multiple sources and the operation reference is bare.

## Parameters and Body

`parameters` support `path`, `query`, and `header`. `requestBody.payload` is evaluated through runtime expressions before sending.

In dry-run mode the HTTP request is not sent. Step outputs still include:

```text
dryRun
method
url
query
bodySize
headerNames
```

## Base URL

Base URL order:

1. `runtime.baseUrls.<sourceName>`
2. `runtime.baseUrl` / CLI `--base-url`
3. `AE_BASE_URL`
4. OpenAPI `servers[0].url`

## Auth

Use `x-ae-runtime.auth` keyed by `sourceDescriptions[*].name`:

```yaml
x-ae-runtime:
  auth:
    billing:
      bearerEnv: BILLING_TOKEN
      apiKeyEnv: BILLING_API_KEY
      apiKeyName: X-API-Key
      headerEnv:
        X-Request-Secret: REQUEST_SECRET
      headers:
        X-Tenant: tenant-a
```

Run `env-check` before execution and do not print secret values.

## Real HTTP Safety

```bash
arazzo-exec run workflow.arazzo.yaml \
  --workflow createInvoiceFlow \
  --input input.yaml \
  --allow-host 127.0.0.1 \
  --allow-method POST \
  --events-jsonl events.jsonl
```

For untrusted workflows, add `--deny-private-network`, `--no-remote-sources`, and `--max-response-bytes`.

## Schemathesis

`arazzo-exec[all]` installs Schemathesis so agents can run OpenAPI generative smoke checks next to the Arazzo workflow when useful:

```bash
uvx --python 3.12 --from "arazzo-exec[all]" schemathesis run openapi.yaml \
  --url http://127.0.0.1:8000 \
  --max-examples 20 \
  --seed 1
```

Run Schemathesis only against intended hosts and with the same safety discipline as real HTTP workflow execution.
