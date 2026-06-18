from __future__ import annotations

import ipaddress
from urllib.parse import urlparse

from .policy import SecurityPolicy


def is_allowed_url(url: str, policy: SecurityPolicy) -> bool:
    return url_policy_error(url, policy) is None


def is_allowed_http_method(method: str, policy: SecurityPolicy) -> bool:
    return method_policy_error(method, policy) is None


def is_allowed_source_url(url: str, policy: SecurityPolicy) -> bool:
    return source_policy_error(url, policy) is None


def url_policy_error(url: str, policy: SecurityPolicy, *, method: str | None = None) -> str | None:
    if method is not None:
        method_error = method_policy_error(method, policy)
        if method_error is not None:
            return method_error
    parsed = urlparse(url)
    scheme = parsed.scheme.lower()
    host = parsed.hostname or ""
    if scheme and scheme not in policy.allowed_schemes:
        return f"URL scheme {scheme!r} is not allowed"
    if not host:
        return "URL host is required"
    if _host_matches(host, policy.denied_hosts):
        return f"Host {host!r} is denied by security policy"
    if policy.allowed_hosts and not _host_matches(host, policy.allowed_hosts):
        return f"Host {host!r} is not in allowed_hosts"
    localhost = _is_localhost(host)
    if localhost and not policy.allow_localhost:
        return f"Localhost URL is denied by security policy: {host!r}"
    if policy.deny_private_network and _is_private_or_special_host(host) and not (localhost and policy.allow_localhost):
        return f"Private/special network URL is denied by security policy: {host!r}"
    return None


def method_policy_error(method: str, policy: SecurityPolicy) -> str | None:
    normalized = method.upper()
    allowed = tuple(item.upper() for item in policy.allowed_methods)
    if allowed and normalized not in allowed:
        return f"HTTP method {normalized} is not allowed"
    return None


def source_policy_error(url: str, policy: SecurityPolicy) -> str | None:
    parsed = urlparse(url)
    if parsed.scheme in {"http", "https"}:
        if not policy.allow_remote_sources:
            return "Remote source loading is disabled by security policy"
        return url_policy_error(url, policy)
    if parsed.scheme and parsed.scheme != "file":
        return f"Source URL scheme {parsed.scheme!r} is not allowed"
    if not policy.allow_file_sources:
        return "File source loading is disabled by security policy"
    return None


def _host_matches(host: str, patterns: tuple[str, ...]) -> bool:
    host_lower = host.lower().rstrip(".")
    for pattern in patterns:
        pattern_lower = pattern.lower().rstrip(".")
        if pattern_lower == "*":
            return True
        if pattern_lower.startswith("*.") and host_lower.endswith(pattern_lower[1:]):
            return True
        if pattern_lower == host_lower:
            return True
    return False


def _is_localhost(host: str) -> bool:
    normalized = host.lower().rstrip(".")
    if normalized == "localhost":
        return True
    try:
        address = ipaddress.ip_address(normalized)
    except ValueError:
        return False
    return address.is_loopback


def _is_private_or_special_host(host: str) -> bool:
    normalized = host.lower().rstrip(".")
    try:
        address = ipaddress.ip_address(normalized)
    except ValueError:
        return normalized == "localhost"
    return any(
        (
            address.is_private,
            address.is_loopback,
            address.is_link_local,
            address.is_multicast,
            address.is_reserved,
            address.is_unspecified,
        )
    )
