#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
arazzo-exec validate "$ROOT/workflow.arazzo.yaml"
arazzo-exec inspect "$ROOT/workflow.arazzo.yaml" --workflow eventFlow
arazzo-exec run "$ROOT/workflow.arazzo.yaml" \
  --workflow eventFlow \
  --input "$ROOT/input.yaml" \
  --events-jsonl "$ROOT/events.jsonl"
arazzo-exec events "$ROOT/events.jsonl" --count-by-type
