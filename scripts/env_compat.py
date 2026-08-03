"""Environment-variable compatibility for Client 1.x."""

from __future__ import annotations

import os
import ipaddress
import warnings
from urllib.parse import urlparse

_WARNED: set[str] = set()


class TransportSecurityError(RuntimeError):
    """A bearer credential would cross an unsafe transport."""


def is_loopback_url(url: str) -> bool:
    parsed = urlparse(url)
    host = (parsed.hostname or "").rstrip(".").lower()
    if host == "localhost":
        return True
    try:
        return ipaddress.ip_address(host).is_loopback
    except ValueError:
        return False


def require_secure_bearer_transport(url: str, token: str | None) -> None:
    if not token:
        return
    parsed = urlparse(url)
    if parsed.scheme not in {"http", "https"} or not parsed.hostname:
        raise TransportSecurityError("Dataset Server URL must be absolute HTTP(S)")
    if parsed.username or parsed.password:
        raise TransportSecurityError("Dataset Server URL must not contain credentials")
    if parsed.scheme == "http" and not is_loopback_url(url):
        raise TransportSecurityError(
            "refusing to send DSM_SERVER_TOKEN over plain HTTP; use HTTPS "
            "(HTTP is allowed only for a loopback test-server)"
        )


def value(canonical: str, legacy: str, default: str | None = None) -> str | None:
    if canonical in os.environ:
        return os.environ[canonical]
    if legacy in os.environ:
        if legacy not in _WARNED:
            warnings.warn(
                f"{legacy} is deprecated; use {canonical}. The alias is removed in Client 2.0.",
                FutureWarning,
                stacklevel=2,
            )
            _WARNED.add(legacy)
        return os.environ[legacy]
    return default
