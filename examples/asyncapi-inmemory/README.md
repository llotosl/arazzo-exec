# AsyncAPI in-memory example

This example uses the built-in in-memory AsyncAPI executor. No Kafka, Redis, or Docker service is required.

```bash
arazzo-exec validate workflow.arazzo.yaml
arazzo-exec inspect workflow.arazzo.yaml --workflow eventFlow
arazzo-exec run workflow.arazzo.yaml \
  --workflow eventFlow \
  --input input.yaml \
  --events-jsonl events.jsonl
arazzo-exec events events.jsonl --count-by-type
```
