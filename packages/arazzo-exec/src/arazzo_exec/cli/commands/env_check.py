from __future__ import annotations

import os
from pathlib import Path

from arazzo_exec.core.io import parse_arazzo_path
from arazzo_exec.core.validation import collect_env_references


def command_env_check(args) -> int:
    document = parse_arazzo_path(Path(args.file))
    refs = collect_env_references(document)
    if not refs:
        print("No env references found")
        return 0
    failed = False
    for ref in sorted(refs, key=lambda item: (item.name, item.pointer)):
        ok = ref.name in os.environ
        print(f"{'ok' if ok else 'missing'} {ref.name} {ref.pointer}")
        failed = failed or not ok
    return 1 if failed else 0
