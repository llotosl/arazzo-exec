# Releasing

This repository publishes the `arazzo-exec` package from `packages/arazzo-exec`.
The root workspace package is not published.

## PyPI Trusted Publisher

Create a pending publisher in PyPI before the first release.

- Project name: `arazzo-exec`
- Owner: `llotosl`
- Repository name: `arazzo-exec`
- Workflow name: `publish.yml`
- Environment name: `pypi`

The publish workflow uses PyPI Trusted Publishing through GitHub OIDC. Do not add
`PYPI_TOKEN`, `TWINE_PASSWORD`, or long-lived upload credentials to GitHub.

## Local Preflight

Build into a clean output directory so stale local artifacts cannot be published:

```bash
uv run pytest -q
uv build --package arazzo-exec --no-sources --clear --out-dir /tmp/arazzo-exec-dist
uv run python scripts/smoke_wheel.py /tmp/arazzo-exec-dist/*.whl
```

## First Release

After the pending publisher is configured and `main` is green:

```bash
git tag v0.1.0
git push origin v0.1.0
```

The `Publish to PyPI` workflow builds, smoke-tests, and publishes the package.

## Post-Publish Check

Verify the package comes from PyPI, not the local workspace:

```bash
uvx --refresh-package arazzo-exec --from "arazzo-exec[all]" arazzo-exec doctor
uvx --refresh-package arazzo-exec --from "arazzo-exec[all]" arazzo-exec extensions
```

## Version Rule

PyPI versions are immutable. If `0.1.0` is published, any fix requires a new
version in `packages/arazzo-exec/pyproject.toml` and
`packages/arazzo-exec/src/arazzo_exec/__init__.py`, followed by a new tag.
