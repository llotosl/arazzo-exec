from __future__ import annotations

import argparse
import shutil
import sys
from pathlib import Path

from .executor import run_arazzo
from .utils import ArazzoExecError, info, redocly_command
from .validator import run_schemathesis, validate_feature


def command_validate(args: argparse.Namespace) -> None:
    validate_feature(Path(args.feature_dir_or_file))


def command_schemathesis(args: argparse.Namespace) -> None:
    run_schemathesis(Path(args.feature_dir), base_url=args.base_url, max_examples=args.max_examples, seed=args.seed)


def command_run(args: argparse.Namespace) -> None:
    run_arazzo(Path(args.feature_dir_or_file), workflow_id=args.workflow, input_path=Path(args.input) if args.input else None, base_url=args.base_url)


def command_doctor(args: argparse.Namespace) -> None:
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
        info(f"{tool:14} {status:48} {label}")
    try:
        info("Redocly command: " + " ".join(redocly_command()))
    except Exception as exc:
        info(f"Redocly command: unavailable ({exc})")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="arazzo-exec", description="Standalone Arazzo workflow execution SDK and CLI")
    sub = parser.add_subparsers(dest="command", required=True)

    validate = sub.add_parser("validate", help="Validate OpenAPI, AsyncAPI, and Arazzo files")
    validate.add_argument("feature_dir_or_file")
    validate.set_defaults(func=command_validate)

    schemathesis = sub.add_parser("schemathesis", help="Run OpenAPI generative smoke checks")
    schemathesis.add_argument("feature_dir")
    schemathesis.add_argument("--base-url")
    schemathesis.add_argument("--max-examples", type=int)
    schemathesis.add_argument("--seed", type=int)
    schemathesis.set_defaults(func=command_schemathesis)

    run = sub.add_parser("run", help="Execute an Arazzo workflow")
    run.add_argument("feature_dir_or_file")
    run.add_argument("--workflow")
    run.add_argument("--input")
    run.add_argument("--base-url")
    run.set_defaults(func=command_run)

    doctor = sub.add_parser("doctor", help="Check local tooling")
    doctor.set_defaults(func=command_doctor)

    return parser


def main(argv: list[str] | None = None) -> None:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        args.func(args)
    except ArazzoExecError as exc:
        print(f"arazzo-exec: error: {exc}", file=sys.stderr)
        raise SystemExit(2) from exc


if __name__ == "__main__":
    main()
