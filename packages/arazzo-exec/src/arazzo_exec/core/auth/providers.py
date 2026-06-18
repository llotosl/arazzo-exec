from __future__ import annotations

import os
from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any

from .abc import AuthProvider
from .request import AuthRequest


@dataclass(frozen=True, slots=True)
class StaticAuthProvider(AuthProvider):
    headers: dict[str, dict[str, str]] = field(default_factory=dict)

    async def headers_for(self, request: AuthRequest) -> dict[str, str]:
        return dict(self.headers.get(request.source_name, {}))


@dataclass(frozen=True, slots=True)
class EnvAuthProvider(AuthProvider):
    bearer_env_by_source: dict[str, str] = field(default_factory=dict)
    api_key_env_by_source: dict[str, tuple[str, str]] = field(default_factory=dict)

    async def headers_for(self, request: AuthRequest) -> dict[str, str]:
        headers: dict[str, str] = {}
        bearer_env = self.bearer_env_by_source.get(request.source_name)
        if bearer_env and os.environ.get(bearer_env):
            headers["Authorization"] = f"Bearer {os.environ[bearer_env]}"
        api_key = self.api_key_env_by_source.get(request.source_name)
        if api_key is not None:
            header_name, env_name = api_key
            if os.environ.get(env_name):
                headers[header_name] = os.environ[env_name]
        return headers


@dataclass(frozen=True, slots=True)
class RuntimeAuthProvider(AuthProvider):
    """Auth provider for runtime config.

    Supported runtime shape::

        {
          "auth": {
            "source-name": {
              "headers": {"X-Tenant": "tenant-a"},
              "headerEnv": {"X-Request-Token": "TOKEN_ENV"},
              "bearer": "plain-token",
              "bearerEnv": "TOKEN_ENV",
              "apiKey": "plain-key",
              "apiKeyEnv": "KEY_ENV",
              "apiKeyName": "X-API-Key"
            }
          }
        }
    """

    async def headers_for(self, request: AuthRequest) -> dict[str, str]:
        auth = request.runtime.get("auth")
        if not isinstance(auth, Mapping):
            return {}
        config = auth.get(request.source_name)
        if not isinstance(config, Mapping):
            return {}
        return _headers_from_config(config)


def _headers_from_config(config: Mapping[str, Any]) -> dict[str, str]:
    headers: dict[str, str] = {}

    static_headers = config.get("headers")
    if isinstance(static_headers, Mapping):
        for key, value in static_headers.items():
            headers[str(key)] = str(_resolve_envish(value))

    env_headers = config.get("headerEnv")
    if isinstance(env_headers, Mapping):
        for key, env_name in env_headers.items():
            if isinstance(env_name, str) and os.environ.get(env_name) is not None:
                headers[str(key)] = os.environ[env_name]

    bearer_env = config.get("bearerEnv")
    if isinstance(bearer_env, str) and os.environ.get(bearer_env):
        headers["Authorization"] = "Bearer " + os.environ[bearer_env]
    bearer = config.get("bearer")
    if isinstance(bearer, str):
        headers["Authorization"] = "Bearer " + bearer

    api_key_name = str(config.get("apiKeyName") or "X-API-Key")
    api_key_env = config.get("apiKeyEnv")
    if isinstance(api_key_env, str) and os.environ.get(api_key_env):
        headers[api_key_name] = os.environ[api_key_env]
    api_key = config.get("apiKey")
    if isinstance(api_key, str):
        headers[api_key_name] = api_key

    return headers


def _resolve_envish(value: Any) -> Any:
    if isinstance(value, str) and value.endswith("_ENV") and os.environ.get(value) is not None:
        return os.environ[value]
    if isinstance(value, str) and os.environ.get(value) is not None:
        return os.environ[value]
    return value
