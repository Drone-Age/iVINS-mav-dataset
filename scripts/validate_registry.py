#!/usr/bin/env python3
"""Validate registry manifests and required starter directories."""

from pathlib import Path
from urllib.parse import urlparse

import yaml

ROOT = Path(__file__).resolve().parents[1]
REQUIRED = {"schema_version", "dataset", "profile", "status", "description", "recordings"}
STATUSES = {"placeholder", "available", "deprecated"}
IMPLEMENTATIONS = ("OpenVINS", "VINS-Mono", "VINS-Fusion", "VINS-NEO")
IVINS_PROFILES = ("dev_0", "dev_2", "dev_3", "prod", "future-products")


def validate_manifest(path: Path) -> list[str]:
    errors: list[str] = []
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        return [f"{path}: manifest must be a mapping"]
    missing = REQUIRED - data.keys()
    if missing:
        errors.append(f"{path}: missing fields: {', '.join(sorted(missing))}")
    if data.get("schema_version") != 1:
        errors.append(f"{path}: schema_version must be 1")
    if data.get("status") not in STATUSES:
        errors.append(f"{path}: unsupported status")
    if not isinstance(data.get("recordings"), list):
        errors.append(f"{path}: recordings must be a list")
    for key, value in data.items():
        if key.endswith("_url") and value:
            parsed = urlparse(str(value))
            if parsed.scheme != "https" or not parsed.netloc:
                errors.append(f"{path}: {key} must be an HTTPS URL")
    for index, recording in enumerate(data.get("recordings") or []):
        if not isinstance(recording, dict):
            errors.append(f"{path}: recording {index} must be a mapping")
            continue
        for key in ("download_url", "ground_truth_url", "license_url"):
            value = recording.get(key)
            if value and urlparse(str(value)).scheme != "https":
                errors.append(f"{path}: recording {index} {key} must use HTTPS")
    return errors


def main() -> int:
    errors: list[str] = []
    manifests = sorted((ROOT / "datasets").glob("**/manifest.yaml"))
    if not manifests:
        errors.append("No dataset manifests found")
    for manifest in manifests:
        errors.extend(validate_manifest(manifest))
    for dataset in ("euroc", "tum-vi"):
        for implementation in IMPLEMENTATIONS:
            path = ROOT / "configurations" / dataset / implementation
            if not path.is_dir():
                errors.append(f"Missing directory: {path.relative_to(ROOT)}")
    for implementation in IMPLEMENTATIONS:
        for profile in IVINS_PROFILES:
            path = ROOT / "configurations" / "ivins" / implementation / profile
            if not path.is_dir():
                errors.append(f"Missing directory: {path.relative_to(ROOT)}")
    if errors:
        print("\n".join(errors))
        return 1
    print(f"Registry valid: {len(manifests)} manifests")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

