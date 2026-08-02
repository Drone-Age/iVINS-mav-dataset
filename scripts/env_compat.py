"""Environment-variable compatibility for Client 1.x."""

from __future__ import annotations

import os
import warnings

_WARNED: set[str] = set()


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
