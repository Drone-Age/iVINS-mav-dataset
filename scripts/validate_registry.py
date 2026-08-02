#!/usr/bin/env python3
"""Deprecated compatibility wrapper for validate_catalog.py."""

from __future__ import annotations

import warnings

try:
    from .validate_catalog import main
except ImportError:  # direct script execution
    from validate_catalog import main


if __name__ == "__main__":
    warnings.warn(
        "validate_registry.py is deprecated; use validate_catalog.py or dsm-client validate. "
        "The wrapper is removed in Client 2.0.",
        FutureWarning,
        stacklevel=1,
    )
    raise SystemExit(main())
