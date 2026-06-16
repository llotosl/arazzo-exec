from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

import yaml


class ArazzoExecError(RuntimeError):
    pass


def info(message: str) -> None:
    print(message, flush=True)


def slugify(feature_id: str, title: str) -> str:
    raw = f"{feature_id}-{title}".strip().lower()
    raw = re.sub(r"[^a-z0-9]+", "-", raw)
    raw = re.sub(r"-+", "-", raw).strip("-")
    if not raw:
        raise ArazzoExecError("Feature id and title produced an empty slug")
    return raw


def load_yaml(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as fh:
        data = yaml.safe_load(fh)
    if not isinstance(data, dict):
        raise ArazzoExecError(f"YAML file must contain an object: {path}")
    return data


def dump_yaml(data: dict[str, Any]) -> str:
    return yaml.safe_dump(data, sort_keys=False, allow_unicode=True)


def load_json(path: Path) -> Any:
    with path.open("r", encoding="utf-8") as fh:
        return json.load(fh)


def write_text(path: Path, content: str, overwrite: bool = False) -> None:
    if path.exists() and not overwrite:
        raise ArazzoExecError(f"File already exists: {path}. Use --force to overwrite.")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


def run_process(command: list[str], *, cwd: Path | None = None, env: dict[str, str] | None = None, check: bool = True) -> subprocess.CompletedProcess[str]:
    info("$ " + " ".join(command))
    try:
        return subprocess.run(command, cwd=cwd, env=env, text=True, stdout=sys.stdout, stderr=sys.stderr, check=check)
    except subprocess.CalledProcessError as exc:
        raise ArazzoExecError(f"Command failed with exit code {exc.returncode}: {' '.join(command)}") from exc


def command_exists(name: str) -> bool:
    return shutil.which(name) is not None


def redocly_command() -> list[str]:
    if shutil.which("redocly"):
        return ["redocly"]
    if shutil.which("npx"):
        version = os.environ.get("AE_REDOCLY_VERSION") or os.environ.get("DEV_SPEC_REDOCLY_VERSION", "latest")
        return ["npx", "--yes", f"@redocly/cli@{version}"]
    raise ArazzoExecError("Redocly CLI is required. Install node/npm or redocly, or run with npx available.")


def find_feature_arazzo(feature_dir: Path) -> Path:
    candidates = sorted((feature_dir / "workflows").glob("*.arazzo.y*ml"))
    if not candidates:
        raise ArazzoExecError(f"No Arazzo workflow found under {feature_dir / 'workflows'}")
    return candidates[0]
