#!/usr/bin/env python3
"""Validate DataSetsManager catalog manifests and required starter directories."""

from pathlib import Path
import re
from urllib.parse import urlparse

import yaml

ROOT = Path(__file__).resolve().parents[1]
REQUIRED = {"schema_version", "dataset", "profile", "status", "description", "recordings"}
STATUSES = {"placeholder", "available", "deprecated"}
FORMAT_STATUSES = {"verified", "resolvable", "local-import", "catalog-only", "not-published", "not-available"}
STANDARD_ID_PATTERN = re.compile(r"^[a-z0-9]+(?:\.[a-z0-9]+)+$")
IMPLEMENTATIONS = ("OpenVINS", "VINS-Mono", "VINS-Fusion", "VINS-NEO")
FAMILY_PROFILES = ("dev_01", "dev_02", "dev_03", "dev_04", "prod", "future-products")


def validate_format(path: Path, label: str, value: object) -> list[str]:
    if not isinstance(value, dict):
        return [f"{path}: {label} must be a mapping"]
    status = value.get("status")
    url = value.get("url")
    mirrors = value.get("mirrors", [])
    errors: list[str] = []
    if status not in FORMAT_STATUSES:
        errors.append(f"{path}: {label} has unsupported status")
    if status in {"verified", "resolvable", "local-import", "catalog-only"}:
        parsed = urlparse(str(url))
        if parsed.scheme not in {"http", "https"} or not parsed.netloc:
            errors.append(f"{path}: {label} requires an HTTP(S) URL")
    elif url is not None:
        errors.append(f"{path}: {label} URL must be null for {status}")
    if not isinstance(mirrors, list) or any(not isinstance(item, str) for item in mirrors):
        errors.append(f"{path}: {label} mirrors must be a list of URLs")
    else:
        if len(set(mirrors)) != len(mirrors) or url in mirrors:
            errors.append(f"{path}: {label} mirrors must be unique and exclude the canonical URL")
        for mirror in mirrors:
            parsed = urlparse(mirror)
            if parsed.scheme not in {"http", "https"} or not parsed.netloc:
                errors.append(f"{path}: {label} mirror requires an HTTP(S) URL")
    resolver = value.get("resolver")
    if resolver is not None:
        if (
            not isinstance(resolver, dict)
            or resolver.get("kind") not in {
                "onedrive-folder", "onedrive-file", "google-drive-folder"
            }
        ):
            errors.append(f"{path}: {label} resolver kind is unsupported")
        else:
            share_url = resolver.get("share_url")
            kind = resolver.get("kind")
            selector = resolver.get("selector")
            parsed = urlparse(str(share_url))
            if parsed.scheme != "https" or not parsed.netloc:
                errors.append(f"{path}: {label} resolver share_url must use HTTPS")
            if kind != "onedrive-file" and (
                not isinstance(selector, str)
                or not selector
                or selector.startswith(("/", "\\"))
                or ".." in selector.replace("\\", "/").split("/")
            ):
                errors.append(f"{path}: {label} resolver requires a safe relative selector")
            if kind == "onedrive-file" and selector is not None:
                errors.append(f"{path}: {label} onedrive-file resolver must not define selector")
        if mirrors:
            errors.append(f"{path}: {label} resolver sources cannot define URL mirrors")
    if status == "resolvable" and resolver is None:
        errors.append(f"{path}: {label} resolvable status requires a resolver")
    return errors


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
    source = data.get("source")
    if source is not None:
        if not isinstance(source, dict) or not source.get("title") or not source.get("url"):
            errors.append(f"{path}: source must contain title and url")
        elif urlparse(str(source["url"])).scheme != "https":
            errors.append(f"{path}: source url must use HTTPS")
    defaults = data.get("download_formats") or {}
    if not isinstance(defaults, dict):
        errors.append(f"{path}: download_formats must be a mapping")
        defaults = {}
    for format_name, value in defaults.items():
        if format_name not in {"ros_bag", "ros_bag2"}:
            errors.append(f"{path}: unsupported download format {format_name}")
        else:
            errors.extend(validate_format(path, f"download_formats.{format_name}", value))
    for key, value in data.items():
        if key.endswith("_url") and value:
            parsed = urlparse(str(value))
            if parsed.scheme != "https" or not parsed.netloc:
                errors.append(f"{path}: {key} must be an HTTPS URL")
    for index, recording in enumerate(data.get("recordings") or []):
        if not isinstance(recording, dict):
            errors.append(f"{path}: recording {index} must be a mapping")
            continue
        standard_id = recording.get("standard_id")
        if not isinstance(standard_id, str) or not STANDARD_ID_PATTERN.fullmatch(standard_id):
            errors.append(f"{path}: recording {index} has invalid or missing standard_id")
        for key in ("download_url", "ground_truth_url", "license_url"):
            value = recording.get(key)
            if value and urlparse(str(value)).scheme != "https":
                errors.append(f"{path}: recording {index} {key} must use HTTPS")
        for format_name in ("ros_bag", "ros_bag2"):
            value = recording.get(format_name, defaults.get(format_name))
            if value is None:
                errors.append(f"{path}: recording {index} missing {format_name} metadata")
            else:
                errors.extend(validate_format(path, f"recording {index} {format_name}", value))
    return errors


def main() -> int:
    errors: list[str] = []
    manifests = sorted((ROOT / "datasets").glob("**/manifest.yaml"))
    if not manifests:
        errors.append("No dataset manifests found")
    for manifest in manifests:
        errors.extend(validate_manifest(manifest))
    standard_ids: dict[str, Path] = {}
    for manifest in manifests:
        data = yaml.safe_load(manifest.read_text(encoding="utf-8"))
        for recording in data.get("recordings") or []:
            standard_id = recording.get("standard_id")
            if not isinstance(standard_id, str):
                continue
            previous = standard_ids.get(standard_id)
            if previous is not None:
                errors.append(
                    f"Duplicate standard_id {standard_id}: "
                    f"{previous.relative_to(ROOT)} and {manifest.relative_to(ROOT)}"
                )
            else:
                standard_ids[standard_id] = manifest
    for dataset in ("euroc", "tum-vi"):
        for implementation in IMPLEMENTATIONS:
            path = ROOT / "configurations" / dataset / implementation
            if not path.is_dir():
                errors.append(f"Missing directory: {path.relative_to(ROOT)}")
    for implementation in IMPLEMENTATIONS:
        for profile in FAMILY_PROFILES:
            path = ROOT / "configurations" / "ivins" / implementation / profile
            if not path.is_dir():
                errors.append(f"Missing directory: {path.relative_to(ROOT)}")
    if errors:
        print("\n".join(errors))
        return 1
    print(f"Catalog valid: {len(manifests)} manifests")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

