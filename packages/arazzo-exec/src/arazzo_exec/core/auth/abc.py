from __future__ import annotations

from abc import ABC, abstractmethod

from .request import AuthRequest


class AuthProvider(ABC):
    @abstractmethod
    async def headers_for(self, request: AuthRequest) -> dict[str, str]:
        raise NotImplementedError
