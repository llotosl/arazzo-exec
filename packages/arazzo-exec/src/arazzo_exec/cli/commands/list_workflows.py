from __future__ import annotations

from pathlib import Path

from arazzo_exec.core.io import parse_arazzo_path


def command_list_workflows(args) -> int:
    document = parse_arazzo_path(Path(args.file))
    for workflow in document.workflows:
        print(workflow.workflow_id)
    return 0
