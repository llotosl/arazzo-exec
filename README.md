# arazzo-exec and agent plugin kit

This repository contains:

- `packages/arazzo-exec`: an extensible Arazzo workflow execution SDK and CLI.
- `marketplace/plugins/arazzo-exec-agent-kit`: Claude and Codex plugin payload.
- `examples/`: runnable reference workflows and custom extension examples.

There is intentionally no `devspec` CLI anymore. Agents should use the repository's existing SDD/planning framework, then use `arazzo-exec` directly for executable workflow validation and execution.

## Why this shape

`arazzo-exec` is the tool that parses, validates, inspects, and runs Arazzo workflows. The plugin kit only teaches agents how to use that tool safely.

The plugin kit must not:

- create a separate brainstorm or planning workflow;
- impose a `.feature-checks` layout;
- wrap `arazzo-exec` in another CLI;
- duplicate validation/run commands that already exist in `arazzo-exec`.

## Repository layout

```text
marketplace/
  plugins/
    arazzo-exec-agent-kit/
      .codex-plugin/
        plugin.json
      .claude-plugin/
        plugin.json
      skills/
        install-arazzo-exec/SKILL.md
        using-arazzo-exec/SKILL.md
        arazzo-exec-extensions/SKILL.md

.agents/
  plugins/
    marketplace.json          # Codex marketplace root

.claude-plugin/
  marketplace.json            # Claude marketplace root

examples/
  openapi-dry-run/
  asyncapi-inmemory/
  custom-extension/
  operation-resolver/

packages/
  arazzo-exec/
    src/arazzo_exec/
      core/          # AST, parser, operation resolution, execution, validation, events, security
      extensions/    # built-in x-ae-* extensions
      cli/           # arazzo-exec CLI
    docs/
      CLI.md
      EXTENSIONS.md
      EVENTS.md
      OPERATIONS.md
      SECURITY.md
```

The root-level marketplace files make the repository installable directly by Codex and Claude. The plugin root remains self-contained under `marketplace/plugins/arazzo-exec-agent-kit/`.

## Install for local development

From the repository root:

```bash
uv sync --all-extras
```

or:

```bash
python -m pip install -e "packages/arazzo-exec[all]"
```

Verify:

```bash
arazzo-exec doctor
arazzo-exec extensions
```

## Main arazzo-exec CLI flow

```bash
arazzo-exec doctor
arazzo-exec extensions
arazzo-exec validate workflow.arazzo.yaml
arazzo-exec list-workflows workflow.arazzo.yaml
arazzo-exec inspect workflow.arazzo.yaml --workflow happyPath
arazzo-exec env-check workflow.arazzo.yaml
arazzo-exec run workflow.arazzo.yaml \
  --workflow happyPath \
  --input input.yaml \
  --events-jsonl events.jsonl
arazzo-exec events events.jsonl --errors
```

For real HTTP execution, scope network access:

```bash
arazzo-exec run workflow.arazzo.yaml \
  --workflow happyPath \
  --input input.yaml \
  --allow-host api.local \
  --allow-method GET \
  --allow-method POST \
  --events-jsonl events.jsonl
```

For safe planning/validation without network calls:

```bash
arazzo-exec run workflow.arazzo.yaml \
  --workflow happyPath \
  --input input.yaml \
  --dry-run \
  --events-jsonl events.jsonl
```

## Examples

### OpenAPI dry-run

```bash
cd examples/openapi-dry-run
arazzo-exec validate workflow.arazzo.yaml
arazzo-exec inspect workflow.arazzo.yaml --workflow happyPath
arazzo-exec run workflow.arazzo.yaml --workflow happyPath --input input.yaml --dry-run --events-jsonl events.jsonl
```

### AsyncAPI in-memory

```bash
cd examples/asyncapi-inmemory
arazzo-exec validate workflow.arazzo.yaml
arazzo-exec run workflow.arazzo.yaml --workflow eventFlow --input input.yaml --events-jsonl events.jsonl
```

### Repo-local custom extension

```bash
cd examples/custom-extension
PYTHONPATH=. arazzo-exec run specs/workflow.arazzo.yaml \
  --workflow customExtensionFlow \
  --input specs/input.yaml \
  --extension company_arazzo_ext:CompanyChecksExtension \
  --events-jsonl events.jsonl
```

### Custom operation resolver

```bash
cd examples/operation-resolver
PYTHONPATH=. arazzo-exec inspect specs/workflow.arazzo.yaml \
  --workflow graphqlFlow \
  --extension company_graphql_ext:GraphQLExtension
PYTHONPATH=. arazzo-exec run specs/workflow.arazzo.yaml \
  --workflow graphqlFlow \
  --input specs/input.yaml \
  --extension company_graphql_ext:GraphQLExtension \
  --events-jsonl events.jsonl
```

## Important package docs

- [`packages/arazzo-exec/README.md`](packages/arazzo-exec/README.md): SDK and CLI quick start.
- [`packages/arazzo-exec/ARCHITECTURE.md`](packages/arazzo-exec/ARCHITECTURE.md): internal architecture.
- [`packages/arazzo-exec/docs/CLI.md`](packages/arazzo-exec/docs/CLI.md): CLI command reference.
- [`packages/arazzo-exec/docs/EXTENSIONS.md`](packages/arazzo-exec/docs/EXTENSIONS.md): custom extension authoring.
- [`packages/arazzo-exec/docs/OPERATIONS.md`](packages/arazzo-exec/docs/OPERATIONS.md): operation resolver registry and custom source types.
- [`packages/arazzo-exec/docs/EVENTS.md`](packages/arazzo-exec/docs/EVENTS.md): typed events and JSONL logs.
- [`packages/arazzo-exec/docs/SECURITY.md`](packages/arazzo-exec/docs/SECURITY.md): runtime security policy.

## Tests

```bash
PYTHONPATH=packages/arazzo-exec/src pytest -q
```

The unit suite does not require Docker, Kafka, Temporal, Postgres, MySQL, or a running HTTP service.

## Release

The publishable Python package is `arazzo-exec` from `packages/arazzo-exec`.
Releases are published to PyPI from GitHub Actions through PyPI Trusted
Publishing when a `v*` tag is pushed.

See [`docs/RELEASING.md`](docs/RELEASING.md) for the pending publisher settings,
local preflight commands, and first-release checklist.

# AI Skills

The `arazzo-exec-agent-kit` plugin contains agent skills for installing and using
`arazzo-exec`. It does not add a new planning framework or a replacement CLI.

## Codex Install

Install the marketplace directly from GitHub:

```bash
codex plugin marketplace add https://github.com/llotosl/arazzo-exec.git
```

Then install or enable `arazzo-exec-agent-kit` from the `arazzo-exec`
marketplace in Codex. For local development from a checkout, use the repository
root as the marketplace root:

```bash
codex plugin marketplace add "$(pwd)"
```

After local plugin changes, start a new Codex thread so the updated skills are
loaded.

## Claude Install

Install the marketplace directly from GitHub:

```bash
claude plugin marketplace add llotosl/arazzo-exec
claude plugin install arazzo-exec-agent-kit@arazzo-exec
```

For local development from a checkout:

```bash
claude plugin validate .
claude plugin validate marketplace/plugins/arazzo-exec-agent-kit
claude plugin marketplace add "$(pwd)" --scope local
claude plugin install arazzo-exec-agent-kit@arazzo-exec
```

Claude plugin skills are namespaced, for example
`/arazzo-exec-agent-kit:install-arazzo-exec`.

## Available Skills

### install-arazzo-exec

Checks that `uvx` is available and verifies `arazzo-exec` with:

```bash
uvx --python 3.12 --from "arazzo-exec[all]" arazzo-exec doctor
uvx --python 3.12 --from "arazzo-exec[all]" arazzo-exec extensions
```

### using-arazzo-exec

Guide for validating, inspecting, env-checking, and running Arazzo workflows
with OpenAPI, AsyncAPI, events JSONL, security controls, and operation
resolution.

### arazzo-exec-extensions

Reference for built-in `x-ae-*` extensions, including runtime assertions and
outputs, auth, DB probes, jobs, Temporal, AsyncAPI/Kafka, Schemathesis, and
Testcontainers.
