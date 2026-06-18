from __future__ import annotations

import argparse
import os
import subprocess
import sys
import tempfile
import venv
from pathlib import Path


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Install and smoke-test an arazzo-exec wheel.")
    parser.add_argument("wheel", type=Path, help="Path to the built arazzo-exec wheel.")
    args = parser.parse_args(argv)

    wheel = args.wheel.resolve()
    if not wheel.exists():
        parser.error(f"Wheel does not exist: {wheel}")
    if not wheel.name.startswith("arazzo_exec-") or wheel.suffix != ".whl":
        parser.error(f"Expected an arazzo-exec wheel, got: {wheel.name}")
    expected_version = _wheel_version(wheel)

    with tempfile.TemporaryDirectory(prefix="arazzo-exec-wheel-smoke-") as tmp:
        venv_dir = Path(tmp) / "venv"
        venv.EnvBuilder(with_pip=True).create(venv_dir)
        python = _venv_python(venv_dir)
        cli = _venv_script(venv_dir, "arazzo-exec")
        env = _venv_env(cli.parent)

        _run([str(python), "-m", "pip", "install", "--disable-pip-version-check", str(wheel)], env=env)
        _run(
            [
                str(python),
                "-c",
                (
                    "import importlib.metadata as metadata; "
                    "import arazzo_exec; "
                    f"assert metadata.version('arazzo-exec') == {expected_version!r}; "
                    f"assert arazzo_exec.__version__ == {expected_version!r}"
                ),
            ],
            env=env,
        )
        _run([str(cli), "--help"], env=env)
        _run([str(cli), "doctor"], env=env)
        _run([str(cli), "extensions"], env=env)

    return 0


def _venv_python(venv_dir: Path) -> Path:
    if os.name == "nt":
        return venv_dir / "Scripts" / "python.exe"
    return venv_dir / "bin" / "python"


def _venv_script(venv_dir: Path, name: str) -> Path:
    if os.name == "nt":
        return venv_dir / "Scripts" / f"{name}.exe"
    return venv_dir / "bin" / name


def _wheel_version(wheel: Path) -> str:
    try:
        return wheel.name.split("-", 2)[1]
    except IndexError as exc:
        raise ValueError(f"Cannot infer version from wheel name: {wheel.name}") from exc


def _venv_env(bin_dir: Path) -> dict[str, str]:
    env = os.environ.copy()
    inherited_path = [
        entry
        for entry in env.get("PATH", "").split(os.pathsep)
        if entry and f"{os.sep}.venv{os.sep}" not in entry and not entry.endswith(f"{os.sep}.venv")
    ]
    env["PATH"] = os.pathsep.join([str(bin_dir), *inherited_path])
    env.pop("PYTHONPATH", None)
    env.pop("VIRTUAL_ENV", None)
    return env


def _run(command: list[str], *, env: dict[str, str]) -> None:
    subprocess.run(command, check=True, env=env)


if __name__ == "__main__":
    raise SystemExit(main())
