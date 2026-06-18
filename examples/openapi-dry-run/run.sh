#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
arazzo-exec validate "$ROOT/workflow.arazzo.yaml"
arazzo-exec inspect "$ROOT/workflow.arazzo.yaml" --workflow happyPath
arazzo-exec env-check "$ROOT/workflow.arazzo.yaml"
arazzo-exec run "$ROOT/workflow.arazzo.yaml" \
  --workflow happyPath \
  --input "$ROOT/input.yaml" \
  --dry-run \
  --events-jsonl "$ROOT/events.jsonl"
arazzo-exec events "$ROOT/events.jsonl" --count-by-type
