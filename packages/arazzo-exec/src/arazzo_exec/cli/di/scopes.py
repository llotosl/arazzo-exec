from __future__ import annotations

try:  # pragma: no cover - optional integration surface.
    from dishka import BaseScope, new_scope
except Exception:  # pragma: no cover
    BaseScope = object  # type: ignore[assignment]

    def new_scope(name: str) -> str:  # type: ignore[override]
        return name


class ArazzoCliScope(BaseScope):  # type: ignore[misc]
    APP = new_scope("APP")
    RUN = new_scope("RUN")
    WORKFLOW = new_scope("WORKFLOW")
    STEP = new_scope("STEP")
    ATTEMPT = new_scope("ATTEMPT")
