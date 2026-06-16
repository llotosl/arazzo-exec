---
name: codegen
description: Generate or refresh dev-spec Arazzo/OpenAPI/AsyncAPI scaffold for a feature.
---

Use this skill for light scaffold generation only. Prefer editing the Arazzo/OpenAPI/AsyncAPI files directly after generation.

Current codegen policy:

- `devspec init` creates the baseline scaffold.
- Update existing feature packs manually or with targeted edits.
- Do not generate Hurl.
- Do not overwrite hand-written Arazzo workflows without explicit user approval.

Future codegen targets:

- Extract OpenAPI feature slice from existing service OpenAPI.
- Extract AsyncAPI feature slice from existing event catalog.
- Generate Arazzo workflow skeleton from brainstormed examples.
- Generate Redocly/Schemathesis settings from affected operationIds.
