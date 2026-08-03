"""Unified DataSetsManager Client command line."""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import sys
from collections.abc import Callable

from scripts import catalog_admin, raw_catalog, validate_catalog
from .runtime import PrepareRunError, prepare_run, stable_json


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
    prepare = commands.add_parser(
        "prepare-run", help="prepare an immutable dataset/runtime run manifest"
    )
    prepare.add_argument("dataset_id")
    prepare.add_argument("--implementation", required=True)
    prepare.add_argument("--suite", required=True)
    prepare.add_argument("--format", choices=("rosbag", "rosbag2"), required=True)
    prepare.add_argument("--profile", help="assert the profile derived from the dataset manifest")
    prepare.add_argument(
        "--server-url", "--dsm-server-url", dest="server_url",
        default=os.environ.get("DSM_SERVER_URL"),
    )
    prepare.add_argument(
        "--cache-dir",
        default=os.environ.get("DSM_CACHE_DIR", str(Path.home() / ".cache" / "datasetsmanager")),
    )
    prepare.add_argument("--allow-test-fixture", action="store_true", help=argparse.SUPPRESS)
    args, forwarded = parser.parse_known_args()
    if args.command == "validate":
        if forwarded:
            parser.error(f"unrecognized arguments: {' '.join(forwarded)}")
        return validate_catalog.main()
    if args.command == "sync":
        return invoke(catalog_admin.main, "dsm-client sync", ["import-catalog", *forwarded])
    if args.command == "prepare-run":
        if forwarded:
            parser.error(f"unrecognized arguments: {' '.join(forwarded)}")
        if not args.server_url:
            parser.error("--server-url or DSM_SERVER_URL is required")
        try:
            value = prepare_run(
                dataset_id=args.dataset_id,
                implementation=args.implementation,
                suite_name=args.suite,
                requested_format=args.format,
                server_url=args.server_url,
                token=os.environ.get("DSM_SERVER_TOKEN", ""),
                cache_dir=Path(args.cache_dir).expanduser(),
                asserted_profile=args.profile,
                allow_test_fixture=args.allow_test_fixture,
            )
            sys.stdout.write(stable_json(value))
            return 0
        except PrepareRunError as exc:
            print(
                json.dumps({"status": "error", "message": str(exc)}, sort_keys=True),
                file=sys.stderr,
            )
            return 2
    if args.command == "raw":
        return invoke(raw_catalog.main, "dsm-client raw", forwarded)
    return invoke(raw_catalog.main, f"dsm-client {args.command}", [args.command, *forwarded])


if __name__ == "__main__":
    raise SystemExit(main())
