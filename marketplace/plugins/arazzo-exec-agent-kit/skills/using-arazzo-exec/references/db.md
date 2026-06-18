# DB Queries and Assertions

DB support uses `x-ae-db` for query/execute steps and `x-ae-db-assert` for post-step assertions. It requires `arazzo-exec[db]` or `[all]` for Postgres/MySQL drivers.

## Query Step

```yaml
- stepId: loadInvoice
  x-ae-db:
    dsnEnv: AE_DATABASE_URL
    queryOne: |
      select id, status
      from invoices
      where id = :invoice_id
    args:
      invoice_id: $inputs.invoiceId
  x-ae-outputs:
    invoiceStatus: $db.row.status
```

## Assertion

```yaml
- stepId: createInvoice
  operationId: $sourceDescriptions.billing.createInvoice
  x-ae-db-assert:
    dsnEnv: AE_DATABASE_URL
    queryOne: |
      select status
      from invoices
      where id = :invoice_id
    args:
      invoice_id: $response.body.id
    expect:
      status: CREATED
```

## Fields

```text
connection
dsn
dsnEnv
sql
queryOne
queryMany
execute
args
expect
```

Statement selection order is `queryOne`, `queryMany`, `execute`, then `sql`. Named SQL parameters use `:name` and are mapped to the current driver.

DSN resolution:

1. managed runtime resource `db.dsn.<connection>`
2. `x-ae-db.dsnEnv`
3. `x-ae-runtime.database.connections.<connection>.dsnEnv`
4. `x-ae-runtime.database.dsnEnv`
5. `AE_DATABASE_URL`
6. `x-ae-db.dsn`
7. runtime `dsn`

Supported DSN families:

```text
postgres://
postgresql://
mysql://
mysql+pymysql://
sqlite://
```

## Outputs and Namespace

DB steps expose:

```text
$db.row
$db.rows
$db.rowCount
$steps.<stepId>.outputs.row
$steps.<stepId>.outputs.rows
$steps.<stepId>.outputs.rowCount
```

If a first row exists, row fields are also copied into step outputs.

## Testcontainers

When `x-ae-runtime.testcontainers` starts a database resource, DB steps can use `connection` to pick it up instead of providing a DSN directly:

```yaml
x-ae-runtime:
  testcontainers:
    postgres:
      billing:
        image: postgres:16

workflows:
  - workflowId: dbFlow
    steps:
      - stepId: queryBilling
        x-ae-db:
          connection: billing
          queryOne: select 1 as ok
```

Do not print DSNs containing credentials. Report missing env variable names only.
