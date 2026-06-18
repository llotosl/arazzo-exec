#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PYTHONPATH="$ROOT${PYTHONPATH:+:$PYTHONPATH}" arazzo-exec validate "$ROOT/specs/workflow.arazzo.yaml" \
  --extension example_company_arazzo_ext:CompanyChecksExtension
PYTHONPATH="$ROOT${PYTHONPATH:+:$PYTHONPATH}" arazzo-exec run "$ROOT/specs/workflow.arazzo.yaml" \
  --workflow customExtensionFlow \
  --input "$ROOT/specs/input.yaml" \
  --extension example_company_arazzo_ext:CompanyChecksExtension \
  --events-jsonl "$ROOT/events.jsonl"
