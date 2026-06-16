# Arazzo Exec and Devspec Package Split Design

Date: 2026-06-16
Status: approved for implementation planning

## Context

The current project is a single Python distribution named `dev-spec` at version `0.2.3`.
It contains both an Arazzo execution layer and an agent-oriented Spec Driven Development layer.

Current implementation files mix these responsibilities:

- `devspec/executor.py`, `devspec/validator.py`, `devspec/redpanda.py`, and `devspec/containers.py` implement Arazzo execution, validation, Schemathesis, and local runtime integrations.
- `devspec/cli.py`, `devspec/feature_pack.py`, `devspec/templates.py`, top-level `skills/`, and `.claude-plugin/plugin.json` implement the dev-spec product workflow for AI-assisted local feature packs.

The project should move to `src` layout and split into two packages:

- `arazzo-exec`: a standalone Arazzo library, SDK, and CLI. It is not an AI-agent harness and must not depend on dev-spec or SDD concepts.
- `devspec`: a Spec Driven Development layer built on top of `arazzo-exec` for local `.feature-checks/<feature-slug>/` feature packs, skills, templates, and agent workflow.

Hurl remains out of scope and must not be reintroduced.

## Goals

- Use a `uv` workspace with two independently buildable distributions.
- Keep `arazzo-exec` independently useful for Arazzo workflow execution and local verification extensions.
- Keep all AI-agent, skill, SDD, and `.feature-checks` conventions in `devspec`.
- Use `x-ae-*` extension keys in generated Arazzo documents.
- Make `devspec` batteries-included by depending on `arazzo-exec[all]`.
- Preserve one-command SDD UX through `devspec` wrappers.
- Commit the design before writing the implementation plan.

## Non-Goals

- Do not keep backward compatibility for old `x-devspec-*` extension names.
- Do not support Hurl files or regenerate any Hurl-based workflow.
- Do not wire checks into repository-wide CI.
- Do not make `arazzo-exec` an AI-agent harness.
- Do not design package publishing automation in this iteration.

## Package Layout

The repository will use this layout:

```text
pyproject.toml
README.md
AGENTS.md
.claude-plugin/plugin.json
skills/
packages/
  arazzo-exec/
    pyproject.toml
    src/
      arazzo_exec/
  devspec/
    pyproject.toml
    src/
      devspec/
docs/
  superpowers/
    specs/
      2026-06-16-arazzo-exec-devspec-split-design.md
```

The root `pyproject.toml` owns the `uv` workspace. Each package owns its own distribution metadata.

## Package Boundaries

### `arazzo-exec`

Distribution: `arazzo-exec`

Import package: `arazzo_exec`

Console script: `arazzo-exec`

Version: `0.1.0`

Responsibilities:

- Load and execute Arazzo workflows.
- Resolve workflow inputs, step outputs, JSON Pointer, JSONPath, and simple inline expressions.
- Execute standard HTTP/OpenAPI steps.
- Support AsyncAPI-compatible Redpanda/Kafka receive operations through optional dependencies.
- Validate OpenAPI, AsyncAPI, and Arazzo documents through Redocly where supported.
- Provide an internal Arazzo 1.1 structural fallback validator.
- Run Schemathesis as an optional OpenAPI smoke layer.
- Provide generic local verification extensions under `x-ae-*`.
- Expose SDK functions that `devspec` can call directly.

`arazzo-exec` must not know about `.feature-checks`, dev-spec skills, agent harnesses, SDD commands, or `x-devspec-*` names.

### `devspec`

Distribution: `devspec`

Import package: `devspec`

Console script: `devspec`

Version: `0.2.3`

Responsibilities:

- Create local `.feature-checks/<feature-slug>/` packs.
- Install Claude/Codex skills into target repositories.
- Maintain SDD feature-pack templates and agent-facing guidance.
- Generate Arazzo/OpenAPI/AsyncAPI feature slices using `x-ae-*` extension keys.
- Provide convenience wrappers over `arazzo_exec` commands.
- Define the SDD run policy: `validate -> schemathesis -> run`.
- Keep checks local to `.feature-checks/<feature-slug>/` unless explicitly promoted.

## Extension Keys

Generated templates and executor implementation will use these keys:

- `x-ae-temporal`
- `x-ae-db`
- `x-ae-job`
- `x-ae-runtime`
- `x-ae-successCriteria`
- `x-ae-outputs`

Old `x-devspec-*` names are removed in this split. No compatibility aliases are required.

## Dependencies and Extras

`arazzo-exec` core dependencies:

- `PyYAML`
- `httpx`
- `jsonschema`
- `jsonpath-ng`

`arazzo-exec` optional extras:

- `schemathesis`: `schemathesis`
- `redpanda`: `confluent-kafka`
- `temporal`: `temporalio`
- `db`: `psycopg[binary]`, `pymysql`
- `containers`: `testcontainers`
- `extensions`: redpanda, temporal, db, containers
- `all`: extensions and schemathesis

`devspec` depends on `arazzo-exec[all]`.

## CLI Design

`arazzo-exec` CLI commands:

- `arazzo-exec validate <feature-dir-or-arazzo-file>`
- `arazzo-exec schemathesis <feature-dir> --base-url ...`
- `arazzo-exec run <feature-dir-or-arazzo-file> --input ... --base-url ...`
- `arazzo-exec doctor`

`devspec` CLI commands:

- `devspec install`
- `devspec init`
- `devspec validate`
- `devspec schemathesis`
- `devspec run`
- `devspec doctor`

`devspec validate` and `devspec schemathesis` delegate to `arazzo_exec`.

`devspec run` runs the SDD policy pipeline:

1. `arazzo_exec.validate_feature`
2. `arazzo_exec.run_schemathesis`
3. `arazzo_exec.run_arazzo`

`arazzo-exec run` executes the Arazzo workflow only. It does not impose the devspec SDD pipeline.

## Skills and Plugin Packaging

Top-level `skills/` remains the canonical skill source.

`.claude-plugin/plugin.json` remains at the repository root and is updated for the `devspec` package identity.

The `devspec` wheel should include the top-level `skills/` content through build configuration rather than keeping hand-maintained duplicate skill directories in source.

The existing duplicated `devspec/skills` and `devspec/skills.tmp` directories should not survive in the new source layout.

## README and Template Updates

Documentation and generated feature-pack templates should show:

- `uv` workspace usage for local development.
- `uvx` usage for `devspec`.
- `arazzo-exec` as a standalone SDK/CLI.
- `x-ae-*` extension names.
- Arazzo as the source of truth.
- No Hurl guidance.

Generated feature packs keep the source-of-truth files:

- `contracts/openapi.feature.yaml`
- `contracts/asyncapi.feature.yaml`
- `workflows/feature.arazzo.yaml`
- `inputs/*.yaml`

`plan.yaml` remains non-primary and is not required.

## Verification Plan

After implementation, verify with fresh commands:

- `uv run devspec doctor`
- `uv run arazzo-exec doctor`
- `uv run devspec init --repo-root <tmp-repo> --feature-id INV-417 --title "Retry invoice charge" --service billing-api --stack fastapi --database postgres --include-redpanda --include-temporal --include-job --base-url http://127.0.0.1:8000`
- `uv run devspec validate <generated-feature-dir>`
- `uv run devspec schemathesis <generated-feature-dir> --base-url http://127.0.0.1:8000`
- `uv run devspec run <generated-feature-dir> --input <generated-feature-dir>/inputs/happy-path.yaml --base-url http://127.0.0.1:8000`
- Import smoke checks for `arazzo_exec` and `devspec`.

Commands that require network downloads or a live backend may fail in this environment. Those failures should be reported with exact output rather than treated as success.

## Risks

- `uv` workspace dependency wiring may require lockfile creation and local package resolution fixes.
- Redocly and Schemathesis execution can be environment-sensitive because they depend on external CLIs or installed package entry points.
- Build configuration for including top-level `skills/` inside the `devspec` wheel needs verification.
- Renaming `x-devspec-*` to `x-ae-*` is intentionally breaking.

## Implementation Scope

The implementation plan should cover:

1. Create workspace and package metadata.
2. Move execution modules into `packages/arazzo-exec/src/arazzo_exec`.
3. Move devspec product modules into `packages/devspec/src/devspec`.
4. Add separate CLIs and SDK delegation points.
5. Rename extension keys in code and templates.
6. Remove old duplicated packaged skills.
7. Update README, plugin metadata, and generated feature-pack text.
8. Run verification and commit the implementation.
