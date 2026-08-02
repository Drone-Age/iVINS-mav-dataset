"""Unified DataSetsManager Client command line."""

from __future__ import annotations

import argparse
import sys
from collections.abc import Callable

from scripts import catalog_admin, raw_catalog, validate_registry


def invoke(main: Callable[[], int], program: str, arguments: list[str]) -> int:
    previous = sys.argv
    try:
        sys.argv = [program, *arguments]
        return main()
    finally:
        sys.argv = previous


def main() -> int:
    parser = argparse.ArgumentParser(prog="dsm-client")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("validate", help="validate dataset and profile manifests")
    commands.add_parser("sync", help="import the canonical server catalog")
    for name in ("fetch", "publish", "raw"):
        commands.add_parser(name)
    args, forwarded = parser.parse_known_args()
    if args.command == "validate":
        if forwarded:
            parser.error(f"unrecognized arguments: {' '.join(forwarded)}")
        return validate_registry.main()
    if args.command == "sync":
        return invoke(catalog_admin.main, "dsm-client sync", ["import-catalog", *forwarded])
    if args.command == "raw":
        return invoke(raw_catalog.main, "dsm-client raw", forwarded)
    return invoke(raw_catalog.main, f"dsm-client {args.command}", [args.command, *forwarded])


if __name__ == "__main__":
    raise SystemExit(main())
