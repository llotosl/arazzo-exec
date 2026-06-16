from __future__ import annotations

from pathlib import Path

import yaml

from arazzo_exec.executor import run_arazzo


def test_extension_only_workflow_does_not_require_base_url(tmp_path: Path) -> None:
    workflow_dir = tmp_path / "workflows"
    inputs_dir = tmp_path / "inputs"
    workflow_dir.mkdir()
    inputs_dir.mkdir()
    arazzo_path = workflow_dir / "feature.arazzo.yaml"
    input_path = inputs_dir / "happy-path.yaml"
    input_path.write_text("{}\n", encoding="utf-8")
    arazzo_path.write_text(
        yaml.safe_dump(
            {
                "arazzo": "1.1.0",
                "info": {"title": "Local job", "version": "0.1.0"},
                "sourceDescriptions": [
                    {"name": "api", "url": "../contracts/openapi.feature.yaml", "type": "openapi"},
                ],
                "workflows": [
                    {
                        "workflowId": "jobOnly",
                        "steps": [
                            {
                                "stepId": "runPythonVersion",
                                "x-ae-job": {"command": ["python", "--version"]},
                                "x-ae-successCriteria": [
                                    {"context": "$job.exitCode", "condition": "$ == 0", "type": "simple"}
                                ],
                            }
                        ],
                    }
                ],
            },
            sort_keys=False,
        ),
        encoding="utf-8",
    )

    run_arazzo(arazzo_path, workflow_id="jobOnly", input_path=input_path)
