from __future__ import annotations

import json
from pathlib import Path

from arazzo_exec.cli.registry import build_cli_registry

from arazzo_exec.core import ArazzoRunner, EventBus, EventRecorder, JsonlEventSink, RuntimeServices
from arazzo_exec.core.events import RedactionEventProcessor

from ..io import load_object, parse_json_object


def command_run(args) -> int:
    inputs = load_object(Path(args.input)) if args.input else {}
    runtime = parse_json_object(args.runtime_json)
    if args.base_url:
        runtime["baseUrl"] = args.base_url
    _apply_security_args(runtime, args)
    recorder = EventRecorder()
    sinks = [recorder]
    if args.events_jsonl:
        sinks.append(JsonlEventSink(Path(args.events_jsonl)))
    services = RuntimeServices.default_local(event_bus=EventBus(sinks=tuple(sinks), processors=(RedactionEventProcessor(),)))
    runner = ArazzoRunner.from_path(Path(args.file), registry=build_cli_registry(args), services=services, event_recorder=recorder)
    result = runner.run(args.workflow, inputs=inputs, runtime=runtime, parallel=args.parallel, raise_on_error=False)
    print(json.dumps(result.to_dict(), ensure_ascii=False, indent=2, default=str))
    return 0 if result.success else 1

def _apply_security_args(runtime: dict[str, object], args) -> None:
    security = dict(runtime.get("security") if isinstance(runtime.get("security"), dict) else {})
    if args.dry_run:
        security["dryRun"] = True
    if args.allow_host:
        security["allowedHosts"] = list(args.allow_host)
    if args.deny_host:
        security["deniedHosts"] = list(args.deny_host)
    if args.allow_method:
        security["allowedMethods"] = [str(method).upper() for method in args.allow_method]
    if args.deny_private_network:
        security["denyPrivateNetwork"] = True
    if args.no_localhost:
        security["allowLocalhost"] = False
    if args.no_file_sources:
        security["allowFileSources"] = False
    if args.no_remote_sources:
        security["allowRemoteSources"] = False
    if args.no_job_execution:
        security["allowJobExecution"] = False
    if args.max_response_bytes is not None:
        security["maxResponseBytes"] = args.max_response_bytes
    if security:
        runtime["security"] = security
