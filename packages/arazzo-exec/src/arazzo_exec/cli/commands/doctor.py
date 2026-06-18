from __future__ import annotations

import shutil

from arazzo_exec.utils import redocly_command


def command_doctor(args) -> int:
    tools = {
        "python": "Python runtime",
        "uv": "uv runner",
        "npx": "fallback runner for Redocly CLI",
        "redocly": "Redocly CLI if installed globally; otherwise npx fallback is used",
        "schemathesis": "Schemathesis CLI when installed with arazzo-exec[schemathesis] or [all]",
        "docker": "Docker for Redpanda/Testcontainers modes",
    }
    for tool, label in tools.items():
        found = shutil.which(tool)
        status = found if found else "missing"
        print(f"{tool:14} {status:48} {label}")
    try:
        print("Redocly command: " + " ".join(redocly_command()))
    except Exception as exc:  # noqa: BLE001 - doctor reports availability, it does not fail.
        print(f"Redocly command: unavailable ({exc})")
    return 0
