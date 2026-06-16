---
name: brainstorm
description: Brainstorm a feature into Arazzo-first executable requirements with OpenAPI, AsyncAPI, Schemathesis, Temporal, DB, Redpanda, and job surfaces.
---

Use this skill at the start of feature planning.

If an installed Superpowers brainstorming skill is visible, use it first. Then continue with dev-spec-specific planning.

Produce:

1. A concise feature goal.
2. Affected REST operations and whether each is new or changed.
3. Affected Redpanda/Kafka-compatible events.
4. Temporal workflows and activities touched by the feature.
5. DB side effects that cannot be observed through public APIs.
6. Periodic job behavior, if relevant.
7. A list of Arazzo workflows to create.
8. Which checks should be standard Arazzo OpenAPI/AsyncAPI steps and which require `x-devspec-*` extensions.
9. Schemathesis scope: affected OpenAPI operationIds and maxExamples/seed.

Do not propose Hurl. The source of truth is Arazzo.
