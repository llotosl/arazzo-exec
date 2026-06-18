from __future__ import annotations

from dataclasses import dataclass, field, replace
from typing import Any, Mapping, Sequence


def _tuple_of_str(value: Any) -> tuple[str, ...]:
    if value is None:
        return ()
    if isinstance(value, str):
        return (value,)
    if isinstance(value, Sequence) and not isinstance(value, (bytes, bytearray, str)):
        return tuple(str(item) for item in value)
    return (str(value),)


def _bool_value(value: Any, *, default: bool) -> bool:
    if value is None:
        return default
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        lowered = value.strip().lower()
        if lowered in {"1", "true", "yes", "y", "on"}:
            return True
        if lowered in {"0", "false", "no", "n", "off"}:
            return False
    return bool(value)


def _int_or_none(value: Any, *, default: int | None) -> int | None:
    if value is None:
        return default
    return int(value)


def _get(mapping: Mapping[str, Any], snake_name: str) -> Any:
    camel = _snake_to_camel(snake_name)
    if snake_name in mapping:
        return mapping[snake_name]
    return mapping.get(camel)


def _snake_to_camel(name: str) -> str:
    parts = name.split("_")
    return parts[0] + "".join(part.capitalize() for part in parts[1:])


@dataclass(frozen=True, slots=True)
class SecurityPolicy:
    allowed_hosts: tuple[str, ...] = ()
    denied_hosts: tuple[str, ...] = ()
    allowed_schemes: tuple[str, ...] = ("http", "https")
    allowed_methods: tuple[str, ...] = ("GET", "POST", "PUT", "PATCH", "DELETE", "HEAD", "OPTIONS")
    deny_private_network: bool = False
    allow_localhost: bool = True
    allow_file_sources: bool = True
    allow_remote_sources: bool = True
    allow_job_execution: bool = True
    allowed_job_commands: tuple[str, ...] = ()
    dry_run: bool = False
    max_response_bytes: int | None = None
    max_step_timeout_ms: int | None = None
    redact_headers: tuple[str, ...] = ("authorization", "x-api-key", "cookie", "set-cookie")
    redact_json_paths: tuple[str, ...] = field(default_factory=tuple)

    @classmethod
    def from_mapping(cls, mapping: Mapping[str, Any], *, base: "SecurityPolicy | None" = None) -> "SecurityPolicy":
        base = base or cls()
        return replace(
            base,
            allowed_hosts=_tuple_of_str(_get(mapping, "allowed_hosts")) or base.allowed_hosts,
            denied_hosts=_tuple_of_str(_get(mapping, "denied_hosts")) or base.denied_hosts,
            allowed_schemes=tuple(scheme.lower() for scheme in (_tuple_of_str(_get(mapping, "allowed_schemes")) or base.allowed_schemes)),
            allowed_methods=tuple(method.upper() for method in (_tuple_of_str(_get(mapping, "allowed_methods")) or base.allowed_methods)),
            deny_private_network=_bool_value(_get(mapping, "deny_private_network"), default=base.deny_private_network),
            allow_localhost=_bool_value(_get(mapping, "allow_localhost"), default=base.allow_localhost),
            allow_file_sources=_bool_value(_get(mapping, "allow_file_sources"), default=base.allow_file_sources),
            allow_remote_sources=_bool_value(_get(mapping, "allow_remote_sources"), default=base.allow_remote_sources),
            allow_job_execution=_bool_value(_get(mapping, "allow_job_execution"), default=base.allow_job_execution),
            allowed_job_commands=_tuple_of_str(_get(mapping, "allowed_job_commands")) or base.allowed_job_commands,
            dry_run=_bool_value(_get(mapping, "dry_run"), default=base.dry_run),
            max_response_bytes=_int_or_none(_get(mapping, "max_response_bytes"), default=base.max_response_bytes),
            max_step_timeout_ms=_int_or_none(_get(mapping, "max_step_timeout_ms"), default=base.max_step_timeout_ms),
            redact_headers=tuple(header.lower() for header in (_tuple_of_str(_get(mapping, "redact_headers")) or base.redact_headers)),
            redact_json_paths=_tuple_of_str(_get(mapping, "redact_json_paths")) or base.redact_json_paths,
        )

    @classmethod
    def from_runtime(cls, runtime: Mapping[str, Any], *, base: "SecurityPolicy | None" = None) -> "SecurityPolicy":
        base = base or cls()
        raw_security = runtime.get("security")
        policy = cls.from_mapping(raw_security, base=base) if isinstance(raw_security, Mapping) else base
        # CLI/runtime shortcuts are intentionally accepted at top-level for convenience.
        top_level: dict[str, Any] = {}
        for key in (
            "allowed_hosts",
            "allowedHosts",
            "denied_hosts",
            "deniedHosts",
            "allowed_schemes",
            "allowedSchemes",
            "allowed_methods",
            "allowedMethods",
            "deny_private_network",
            "denyPrivateNetwork",
            "allow_localhost",
            "allowLocalhost",
            "allow_file_sources",
            "allowFileSources",
            "allow_remote_sources",
            "allowRemoteSources",
            "allow_job_execution",
            "allowJobExecution",
            "allowed_job_commands",
            "allowedJobCommands",
            "dry_run",
            "dryRun",
            "max_response_bytes",
            "maxResponseBytes",
            "max_step_timeout_ms",
            "maxStepTimeoutMs",
        ):
            if key in runtime:
                top_level[key] = runtime[key]
        return cls.from_mapping(top_level, base=policy) if top_level else policy

    def method_allowed(self, method: str) -> bool:
        return method.upper() in {item.upper() for item in self.allowed_methods}
