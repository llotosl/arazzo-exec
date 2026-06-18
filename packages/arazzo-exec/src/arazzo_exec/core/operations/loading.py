from __future__ import annotations

from arazzo_exec.core.io.source_loader import LoadedSourceDocument

from .abc import OperationResolveRequest


async def load_source_document(request: OperationResolveRequest) -> LoadedSourceDocument:
    return await request.load_source()
