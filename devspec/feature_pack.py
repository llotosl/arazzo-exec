from __future__ import annotations

import os
from pathlib import Path

from .templates import FeatureMetadata, arazzo_feature, asyncapi_feature, input_happy_path, openapi_feature, redocly_config, redpanda_compose
from .utils import DevSpecError, slugify, write_text


def feature_readme(meta: FeatureMetadata) -> str:
    uvx_hint = "uvx --from /path/to/dev-spec-arazzo/dev-spec devspec"
    return f"""
# {meta.feature_id}: {meta.title}

This is a local Arazzo-first dev-spec feature pack. It is not a repository-wide test standard and is not intended for CI by default.

## Source of truth

- `workflows/feature.arazzo.yaml` is the executable feature specification.
- `contracts/openapi.feature.yaml` is the REST feature slice.
- `contracts/asyncapi.feature.yaml` is the Redpanda/Kafka-compatible event feature slice.
- `inputs/happy-path.yaml` provides reproducible workflow inputs.

## Run

```bash
{uvx_hint} run .feature-checks/{meta.slug} --input .feature-checks/{meta.slug}/inputs/happy-path.yaml --base-url {meta.base_url}
```

## Validate contracts only

```bash
{uvx_hint} validate .feature-checks/{meta.slug}
```

## Run Schemathesis smoke only

```bash
{uvx_hint} schemathesis .feature-checks/{meta.slug} --base-url {meta.base_url}
```

## Redpanda local broker

If this pack includes Redpanda steps, start the local broker with:

```bash
docker compose -f .feature-checks/{meta.slug}/infra/redpanda.compose.yaml up -d
export DEV_SPEC_REDPANDA_BOOTSTRAP_SERVERS=localhost:19092
```

The AsyncAPI contract still uses `protocol: kafka`; Redpanda is only the local lightweight runtime.

## Agent rules

1. Edit `workflows/feature.arazzo.yaml`, `contracts/openapi.feature.yaml`, and `contracts/asyncapi.feature.yaml` during planning.
2. Do not add Hurl files. Arazzo is the workflow source of truth.
3. Use `x-devspec-*` extensions only for local verification actions outside OpenAPI/AsyncAPI: Temporal, DB, jobs, testcontainers/runtime.
4. Do not change contracts during implementation unless the requirement changes.
5. Run `validate`, then `schemathesis`, then `run`.
""".lstrip()


def create_feature_pack(
    repo_root: Path,
    *,
    feature_id: str,
    title: str,
    service: str,
    stack: str,
    database: str,
    include_redpanda: bool,
    include_temporal: bool,
    include_job: bool,
    base_url: str,
    output_root: str = ".feature-checks",
    force: bool = False,
) -> Path:
    if stack not in {"fastapi", "flask", "python"}:
        raise DevSpecError("This dev-spec profile currently targets Python/FastAPI/Flask services.")
    if database not in {"postgres", "mysql", "none"}:
        raise DevSpecError("database must be one of: postgres, mysql, none")
    slug = slugify(feature_id, title)
    meta = FeatureMetadata(
        feature_id=feature_id,
        title=title,
        slug=slug,
        service=service,
        stack=stack,
        database=database,
        include_redpanda=include_redpanda,
        include_temporal=include_temporal,
        include_job=include_job,
        base_url=base_url,
    )
    feature_dir = repo_root / output_root / slug
    if feature_dir.exists() and not force:
        raise DevSpecError(f"Feature pack already exists: {feature_dir}. Use --force to overwrite.")

    for directory in ["contracts", "workflows", "inputs", "reports", "infra", "probes/db", "support"]:
        (feature_dir / directory).mkdir(parents=True, exist_ok=True)

    write_text(feature_dir / "README.md", feature_readme(meta), overwrite=force)
    write_text(feature_dir / "redocly.yaml", redocly_config(), overwrite=force)
    write_text(feature_dir / "contracts" / "openapi.feature.yaml", openapi_feature(meta), overwrite=force)
    write_text(feature_dir / "contracts" / "asyncapi.feature.yaml", asyncapi_feature(meta), overwrite=force)
    write_text(feature_dir / "workflows" / "feature.arazzo.yaml", arazzo_feature(meta), overwrite=force)
    write_text(feature_dir / "inputs" / "happy-path.yaml", input_happy_path(), overwrite=force)
    write_text(feature_dir / "probes" / "db" / "assert_charge_attempt_created.sql", "SELECT 1 AS ok;\n", overwrite=force)
    if include_redpanda:
        write_text(feature_dir / "infra" / "redpanda.compose.yaml", redpanda_compose(), overwrite=force)
    write_text(feature_dir / "reports" / ".gitignore", "*\n!.gitignore\n", overwrite=force)
    write_text(feature_dir / "support" / "devspec_hooks.py", """\
from __future__ import annotations

# Optional hook module for custom dev-spec executor integrations.
# Add imports or factories here if you prefer not to reference production modules directly from Arazzo.
""", overwrite=force)
    os.chmod(feature_dir, 0o755)
    return feature_dir
