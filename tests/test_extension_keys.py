from __future__ import annotations

from pathlib import Path

import pytest
import yaml

from arazzo_exec.utils import ArazzoExecError
from arazzo_exec.validator import validate_feature


def write_minimal_feature(root: Path, *, extension_key: str) -> Path:
    feature_dir = root / "feature"
    contracts = feature_dir / "contracts"
    workflows = feature_dir / "workflows"
    contracts.mkdir(parents=True)
    workflows.mkdir(parents=True)
    (feature_dir / "redocly.yaml").write_text("extends:\n  - minimal\n", encoding="utf-8")
    (contracts / "openapi.feature.yaml").write_text(
        yaml.safe_dump(
            {
                "openapi": "3.1.0",
                "info": {"title": "Test", "version": "0.1.0"},
                "paths": {},
            },
            sort_keys=False,
        ),
        encoding="utf-8",
    )
    (contracts / "asyncapi.feature.yaml").write_text(
        yaml.safe_dump(
            {
                "asyncapi": "3.0.0",
                "info": {"title": "Test", "version": "0.1.0"},
                "channels": {},
                "operations": {},
            },
            sort_keys=False,
        ),
        encoding="utf-8",
    )
    (workflows / "feature.arazzo.yaml").write_text(
        yaml.safe_dump(
            {
                "arazzo": "1.1.0",
                "info": {"title": "Test", "version": "0.1.0"},
                "sourceDescriptions": [
                    {"name": "api", "url": "../contracts/openapi.feature.yaml", "type": "openapi"},
                    {"name": "events", "url": "../contracts/asyncapi.feature.yaml", "type": "asyncapi"},
                ],
                "workflows": [
                    {
                        "workflowId": "happyPath",
                        "steps": [
                            {
                                "stepId": "job",
                                extension_key: {"command": ["python", "--version"]},
                            }
                        ],
                    }
                ],
            },
            sort_keys=False,
        ),
        encoding="utf-8",
    )
    return feature_dir


def test_internal_validator_accepts_x_ae_extension(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    feature_dir = write_minimal_feature(tmp_path, extension_key="x-ae-job")
    monkeypatch.setattr("arazzo_exec.validator._run_redocly_lint", lambda *args, **kwargs: False)

    validate_feature(feature_dir)


def test_internal_validator_rejects_old_x_devspec_extension(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    feature_dir = write_minimal_feature(tmp_path, extension_key="x-" + "devspec-job")
    monkeypatch.setattr("arazzo_exec.validator._run_redocly_lint", lambda *args, **kwargs: False)

    with pytest.raises(ArazzoExecError):
        validate_feature(feature_dir)
