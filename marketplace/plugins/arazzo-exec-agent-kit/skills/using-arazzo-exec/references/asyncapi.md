# AsyncAPI and Kafka Workflows

AsyncAPI support resolves `operationId`, `operationPath`, or `channelPath` into `asyncapi.operation` or `asyncapi.channel`.

Default registry includes an in-memory AsyncAPI executor. Use CLI `--kafka` for the Kafka/Redpanda executor.

## In-Memory Send and Receive

Use in-memory mode for fast local workflow checks without Kafka:

```yaml
sourceDescriptions:
  - name: events
    type: asyncapi
    url: ./asyncapi.yaml

workflows:
  - workflowId: eventFlow
    inputs:
      type: object
      required: [orderId]
      properties:
        orderId: {type: string}
    steps:
      - stepId: publishOrder
        operationId: $sourceDescriptions.events.publishOrder
        action: send
        requestBody:
          payload:
            orderId: $inputs.orderId
        parameters:
          - name: correlationId
            in: header
            value: $inputs.orderId
      - stepId: receiveOrder
        operationId: $sourceDescriptions.events.receiveOrder
        action: receive
        correlationId: $inputs.orderId
```

Namespaces and outputs include `message.payload`, `message.headers`, `message.topic`, and `message.channel`.

## References

```yaml
operationId: $sourceDescriptions.events.publishOrder
operationPath: $sourceDescriptions.events#/operations/publishOrder
channelPath: $sourceDescriptions.events#/channels/orders.created
```

## Kafka / Redpanda

Kafka mode uses `x-ae-kafka` and requires `--kafka` plus `arazzo-exec[kafka]` or `[all]`.

```yaml
- stepId: publishOrder
  operationId: $sourceDescriptions.events.publishOrder
  action: send
  x-ae-executor:
    name: kafka.asyncapi
  x-ae-kafka:
    connection: default
    bootstrapServersEnv: AE_KAFKA_BOOTSTRAP_SERVERS
    key: $inputs.orderId
    payload:
      orderId: $inputs.orderId
    headers:
      correlationId: $inputs.orderId
```

Run:

```bash
arazzo-exec run workflow.arazzo.yaml \
  --workflow kafkaFlow \
  --input input.yaml \
  --kafka \
  --events-jsonl kafka-events.jsonl
```

`x-ae-kafka` fields:

```text
connection
bootstrapServers
bootstrapServersEnv
topic
groupId
key
payload
headers
```

Bootstrap resolution order:

1. runtime resource `kafka.bootstrapServers.<connection>`
2. `x-ae-runtime.kafka.<connection>.bootstrapServersEnv`
3. `x-ae-runtime.kafka.<connection>.bootstrapServers`
4. `x-ae-kafka.bootstrapServersEnv`
5. `AE_KAFKA_BOOTSTRAP_SERVERS`
6. `x-ae-kafka.bootstrapServers`

Kafka outputs include `kafka.topic`, `kafka.payload`, `kafka.key`, and `kafka.headers`. Receive can filter by `correlationId`.

## Events

In-memory AsyncAPI emits:

```text
asyncapi.message.sent
asyncapi.message.received
```

Kafka emits:

```text
kafka.message.sent
kafka.message.received
```
