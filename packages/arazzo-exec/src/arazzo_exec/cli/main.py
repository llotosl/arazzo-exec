from __future__ import annotations

import argparse
import sys

from .commands import command_doctor, command_env_check, command_events, command_extensions, command_inspect, command_list_workflows, command_run, command_validate
from .registry import add_registry_arguments


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="arazzo-exec", description="Arazzo workflow execution SDK and CLI")
    sub = parser.add_subparsers(dest="command", required=True)

    run = sub.add_parser("run", help="Execute an Arazzo workflow")
    run.add_argument("file", help="Arazzo YAML/JSON file")
    run.add_argument("--workflow", help="workflowId to execute")
    run.add_argument("--input", help="YAML/JSON input object")
    run.add_argument("--runtime-json", help="Additional runtime config as JSON object")
    run.add_argument("--base-url", help="Shortcut for runtime.baseUrl")
    run.add_argument("--parallel", action="store_true", help="Run independent DAG steps concurrently")
    run.add_argument("--events-jsonl", help="Write typed execution events as JSONL")
    run.add_argument("--dry-run", action="store_true", help="Resolve and validate HTTP steps without sending HTTP requests")
    run.add_argument("--allow-host", action="append", default=[], help="Allow HTTP host. Can be repeated. Supports *.example.com")
    run.add_argument("--deny-host", action="append", default=[], help="Deny HTTP host. Can be repeated")
    run.add_argument("--allow-method", action="append", default=[], help="Allowed HTTP method. Can be repeated")
    run.add_argument("--deny-private-network", action="store_true", help="Deny localhost/private/link-local HTTP targets")
    run.add_argument("--no-localhost", action="store_true", help="Deny localhost HTTP targets")
    run.add_argument("--no-file-sources", action="store_true", help="Disable local file sourceDescription loading")
    run.add_argument("--no-remote-sources", action="store_true", help="Disable remote sourceDescription loading")
    run.add_argument("--no-job-execution", action="store_true", help="Disable local x-ae-job execution")
    run.add_argument("--max-response-bytes", type=int, help="Maximum HTTP/source response size in bytes")
    add_registry_arguments(run)
    run.set_defaults(func=command_run)

    validate = sub.add_parser("validate", help="Validate an Arazzo document with the executable profile")
    validate.add_argument("file", help="Arazzo YAML/JSON file")
    add_registry_arguments(validate)
    validate.set_defaults(func=command_validate)

    list_workflows = sub.add_parser("list-workflows", help="List workflowId values")
    list_workflows.add_argument("file", help="Arazzo YAML/JSON file")
    list_workflows.set_defaults(func=command_list_workflows)

    inspect = sub.add_parser("inspect", help="Show execution plan and selected executors")
    inspect.add_argument("file", help="Arazzo YAML/JSON file")
    inspect.add_argument("--workflow", help="workflowId to inspect")
    add_registry_arguments(inspect)
    inspect.set_defaults(func=command_inspect)

    env_check = sub.add_parser("env-check", help="Check env vars referenced by x-ae-* runtime/extensions")
    env_check.add_argument("file", help="Arazzo YAML/JSON file")
    add_registry_arguments(env_check)
    env_check.set_defaults(func=command_env_check)

    events = sub.add_parser("events", help="Read and filter an execution events JSONL file")
    events.add_argument("file", help="Events JSONL file")
    events.add_argument("--type", help="Filter by event type")
    events.add_argument("--step", help="Filter by stepId")
    events.add_argument("--workflow", help="Filter by workflowId")
    events.add_argument("--errors", action="store_true", help="Only show error events")
    events.add_argument("--count-by-type", action="store_true", help="Print counts by event type")
    events.add_argument("--limit", type=int, help="Maximum number of events to show")
    events.add_argument("--format", choices=("text", "json"), default="text", help="Output format")
    events.set_defaults(func=command_events)

    extensions = sub.add_parser("extensions", help="List registered extensions and extension points")
    add_registry_arguments(extensions)
    extensions.set_defaults(func=command_extensions)

    doctor = sub.add_parser("doctor", help="Check local tooling")
    doctor.set_defaults(func=command_doctor)

    return parser


def main(argv: list[str] | None = None) -> None:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        exit_code = int(args.func(args))
    except Exception as exc:  # noqa: BLE001 - CLI converts SDK errors into process errors.
        print(f"arazzo-exec: error: {exc}", file=sys.stderr)
        raise SystemExit(2) from exc
    raise SystemExit(exit_code)


if __name__ == "__main__":
    main()
