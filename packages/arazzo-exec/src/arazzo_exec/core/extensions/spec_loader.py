from __future__ import annotations

from typing import Any

from arazzo_exec.core.ast import Step
from arazzo_exec.core.mapping import DataclassMapper, default_mapper

from .abc import ExtensionSpecLoader


class RawExtensionSpecLoader(ExtensionSpecLoader):
    def __init__(self, field_name: str) -> None:
        self.field_name = field_name

    def load(self, step: Step) -> object | None:
        return step.extensions.get(self.field_name)


class DataclassExtensionSpecLoader(ExtensionSpecLoader):
    def __init__(self, field_name: str, spec_type: type[Any], mapper: DataclassMapper | None = None) -> None:
        self.field_name = field_name
        self.spec_type = spec_type
        self.mapper = mapper or default_mapper()

    def load(self, step: Step) -> object | None:
        raw = step.extensions.get(self.field_name)
        if raw is None:
            return None
        return self.mapper.load(raw, self.spec_type)
