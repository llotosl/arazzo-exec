from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Sequence

from .diagnostic import Diagnostic


class DocumentValidator(ABC):
    @abstractmethod
    def validate(self, target: object) -> Sequence[Diagnostic]:
        raise NotImplementedError
