from __future__ import annotations

import importlib.metadata


def test_package_versions_are_split() -> None:
    assert importlib.metadata.version("arazzo-exec") == "0.1.0"
    assert importlib.metadata.version("devspec") == "0.2.3"


def test_public_imports_are_available() -> None:
    import arazzo_exec
    import devspec

    assert arazzo_exec.__version__ == "0.1.0"
    assert devspec.__version__ == "0.2.3"


def test_arazzo_exec_sdk_exports() -> None:
    from arazzo_exec import run_arazzo, run_schemathesis, validate_feature

    assert callable(run_arazzo)
    assert callable(run_schemathesis)
    assert callable(validate_feature)
