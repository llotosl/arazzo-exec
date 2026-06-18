from __future__ import annotations

import json
from dataclasses import asdict, is_dataclass
from pathlib import Path
from typing import Any

from .event import ExecutionEvent
from .reader import JsonlEventReader
from .sink import EventSink


class JsonlEventSink(EventSink):
    def __init__(self, path: str | Path) -> None:
        self._path = Path(path)

    async def emit(self, event: ExecutionEvent) -> None:
        self._path.parent.mkdir(parents=True, exist_ok=True)
        with self._path.open("a", encoding="utf-8") as stream:
            stream.write(json.dumps(to_jsonable(event), ensure_ascii=False, default=str) + "\n")


class JsonlEventLog:
    @staticmethod
    def read(path: str | Path) -> JsonlEventReader:
        records: list[dict[str, Any]] = []
        with Path(path).open("r", encoding="utf-8") as stream:
            for line_number, line in enumerate(stream, start=1):
                stripped = line.strip()
                if not stripped:
                    continue
                try:
                    parsed = json.loads(stripped)
                except json.JSONDecodeError as exc:
                    raise ValueError(f"Invalid JSONL event at line {line_number}: {exc}") from exc
                if not isinstance(parsed, dict):
                    raise ValueError(f"Invalid JSONL event at line {line_number}: expected object")
                records.append(parsed)
        return JsonlEventReader.from_records(records)


def to_jsonable(value: Any) -> Any:
    if is_dataclass(value):
        return {key: to_jsonable(item) for key, item in asdict(value).items()}
    if isinstance(value, dict):
        return {str(key): to_jsonable(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [to_jsonable(item) for item in value]
    return value
