#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PYTHONPATH="$ROOT${PYTHONPATH:+:$PYTHONPATH}" arazzo-exec validate "$ROOT/specs/workflow.arazzo.yaml" \
  --extension company_graphql_ext:GraphQLExtension
PYTHONPATH="$ROOT${PYTHONPATH:+:$PYTHONPATH}" arazzo-exec inspect "$ROOT/specs/workflow.arazzo.yaml" \
  --workflow graphqlFlow \
  --extension company_graphql_ext:GraphQLExtension
PYTHONPATH="$ROOT${PYTHONPATH:+:$PYTHONPATH}" arazzo-exec run "$ROOT/specs/workflow.arazzo.yaml" \
  --workflow graphqlFlow \
  --input "$ROOT/specs/input.yaml" \
  --extension company_graphql_ext:GraphQLExtension \
  --events-jsonl "$ROOT/events.jsonl"
arazzo-exec events "$ROOT/events.jsonl" --type operation.resolved
