from __future__ import annotations

from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def test_devspec_package_is_removed_from_workspace() -> None:
    assert not (ROOT / "packages" / "devspec").exists()
    pyproject = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
    assert '"packages/devspec"' not in pyproject
    assert 'devspec = { workspace = true }' not in pyproject
    assert 'dependencies = ["arazzo-exec"]' in pyproject


def test_public_arazzo_exec_imports_are_available() -> None:
    import arazzo_exec

    assert arazzo_exec.__version__ == "0.1.0"


def test_arazzo_exec_sdk_exports() -> None:
    from arazzo_exec import ArazzoRunner, AsyncArazzoRunner, build_default_registry, run_arazzo

    assert callable(run_arazzo)
    assert callable(build_default_registry)
    assert ArazzoRunner is not None
    assert AsyncArazzoRunner is not None
