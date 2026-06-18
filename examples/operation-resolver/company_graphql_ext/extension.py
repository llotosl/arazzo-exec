from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from arazzo_exec.core import (
    ArazzoExtension,
    ExtensionRegistry,
    OperationResolveRequest,
    OperationResolver,
    OperationResolverRegistration,
    ResolvedOperation,
    SourceTypeOperationResolverSelector,
    StepExecutor,
    StepExecutorKind,
    StepExecutorRegistration,
    StepResult,
)
from arazzo_exec.core.executors import ResolvedOperationKindSelector
from arazzo_exec.core.extensions import ExtensionManifest


@dataclass(frozen=True, slots=True)
class GraphQLOperationMetadata:
    operation_name: str
    document: str


@dataclass(frozen=True, slots=True)
class GraphQLOperationResolver(OperationResolver):
    async def resolve(self, request: OperationResolveRequest) -> ResolvedOperation:
        # GraphQL SDL/documents are not YAML/JSON, so this example reads the file
        # directly instead of using the default structured source loader. A real
        # reusable extension should provide a dedicated GraphQL source loader or
        # parser.
        base_path = request.document.path.parent if request.document.path is not None else Path.cwd()
        source_path = Path(request.source.url)
        if not source_path.is_absolute():
            source_path = base_path / source_path
        document_text = source_path.read_text(encoding="utf-8")
        operation_name = request.reference.value
        if f"query {operation_name}" not in document_text and f"mutation {operation_name}" not in document_text:
            raise ValueError(f"GraphQL operation {operation_name!r} was not found in {request.source.url}")
        return ResolvedOperation(
            resolver_name="company.graphql.schema",
            source_name=request.source.name,
            source_type="graphql",
            source_url=request.source.url,
            reference=request.reference,
            kind="graphql.operation",
            operation_key=operation_name,
            raw_operation={"operationName": operation_name},
            raw_source_document=document_text,
            metadata=GraphQLOperationMetadata(operation_name=operation_name, document=document_text),
            extensions={},
        )


@dataclass(frozen=True, slots=True)
class GraphQLMockExecutor(StepExecutor):
    async def execute(self, request, spec: object | None) -> StepResult:
        operation = request.resolved_operation
        operation_key = None if operation is None else operation.operation_key
        return StepResult.succeeded(
            request.step.step_id,
            outputs={
                "operation": operation_key,
                "userId": request.run_state.inputs.get("userId"),
                "email": "ada@example.com",
            },
            namespaces={
                "graphql": {
                    "data": {
                        "user": {
                            "id": request.run_state.inputs.get("userId"),
                            "email": "ada@example.com",
                        }
                    }
                }
            },
        )


@dataclass(frozen=True, slots=True)
class GraphQLExtension(ArazzoExtension):
    @property
    def manifest(self) -> ExtensionManifest:
        return ExtensionManifest(
            name="company.graphql",
            version="1.0.0",
            keys=("x-company-graphql",),
            package_extra=None,
            description="Example GraphQL operation resolver and mock executor.",
        )

    def register(self, registry: ExtensionRegistry) -> None:
        registry.register_operation_resolver(
            OperationResolverRegistration(
                name="company.graphql.schema",
                selector=SourceTypeOperationResolverSelector("graphql"),
                resolver=GraphQLOperationResolver(),
                description="Resolve GraphQL operations by operation name.",
                produced_kinds=("graphql.operation",),
            )
        )
        registry.register_step_executor(
            StepExecutorRegistration(
                name="company.graphql.mock",
                kind=StepExecutorKind.STANDARD_OPERATION,
                selector=ResolvedOperationKindSelector("graphql.operation"),
                executor=GraphQLMockExecutor(),
            )
        )
