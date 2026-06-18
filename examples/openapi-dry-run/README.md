# OpenAPI dry-run example

This example validates and plans an OpenAPI-backed Arazzo workflow without sending a real HTTP request.

```bash
arazzo-exec validate workflow.arazzo.yaml
arazzo-exec inspect workflow.arazzo.yaml --workflow happyPath
arazzo-exec env-check workflow.arazzo.yaml
arazzo-exec run workflow.arazzo.yaml \
  --workflow happyPath \
  --input input.yaml \
  --dry-run \
  --events-jsonl events.jsonl
arazzo-exec events events.jsonl --count-by-type
```
