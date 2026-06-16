# dev-spec agent guidance

Use Arazzo as the source of truth. Do not generate Hurl files.

During planning:
1. Create or update `contracts/openapi.feature.yaml` for changed REST operations.
2. Create or update `contracts/asyncapi.feature.yaml` for changed Redpanda/Kafka-compatible events.
3. Create or update `workflows/feature.arazzo.yaml` with executable workflows.
4. Use `x-devspec-temporal`, `x-devspec-db`, `x-devspec-job`, and `x-devspec-runtime` only for local verification actions outside OpenAPI/AsyncAPI.
5. Keep checks local to `.feature-checks/<feature>/` unless explicitly asked to promote them.

During implementation:
1. Do not modify contracts unless requirements change.
2. Run `devspec validate` first.
3. Run `devspec schemathesis` for affected OpenAPI operations.
4. Run `devspec run` for the full local workflow.
