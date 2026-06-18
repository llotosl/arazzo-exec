from __future__ import annotations

import json
from pathlib import Path

from arazzo_exec.core.events import JsonlEventLog


def command_events(args) -> int:
    reader = JsonlEventLog.read(Path(args.file))
    records = list(reader.all())
    if args.type:
        records = [record for record in records if record.type == args.type]
    if args.step:
        records = [record for record in records if record.step_id == args.step]
    if args.workflow:
        records = [record for record in records if record.workflow_id == args.workflow]
    if args.errors:
        records = [record for record in records if record.error is not None or record.severity == "error"]
    if args.count_by_type:
        counts: dict[str, int] = {}
        for record in records:
            counts[record.type] = counts.get(record.type, 0) + 1
        for event_type, count in sorted(counts.items()):
            print(f"{event_type} {count}")
        return 0
    if args.limit is not None:
        records = records[: max(0, args.limit)]
    if args.format == "json":
        print(json.dumps([dict(record.raw) for record in records], ensure_ascii=False, indent=2, default=str))
        return 0
    for record in records:
        timestamp = record.raw.get("timestamp", "-")
        workflow = record.workflow_id or "-"
        step = record.step_id or "-"
        print(f"{timestamp} {record.severity:7} {record.type:28} workflow={workflow} step={step}")
    return 0
