# OperationResolverRegistry example

This example adds a custom `graphql` source type. The operation resolver turns `operationId: $sourceDescriptions.users.GetUser` into a `ResolvedOperation(kind="graphql.operation")`, then a mock executor handles that resolved operation.

```bash
PYTHONPATH=. arazzo-exec inspect specs/workflow.arazzo.yaml \
  --workflow graphqlFlow \
  --extension company_graphql_ext:GraphQLExtension

PYTHONPATH=. arazzo-exec run specs/workflow.arazzo.yaml \
  --workflow graphqlFlow \
  --input specs/input.yaml \
  --extension company_graphql_ext:GraphQLExtension \
  --events-jsonl events.jsonl

arazzo-exec events events.jsonl --type operation.resolved
```
