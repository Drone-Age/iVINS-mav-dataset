#!/usr/bin/env python3
"""Manage external ROS data in a local, non-versioned raw-data catalog."""

from __future__ import annotations

import argparse
import base64
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
import hashlib
import http.client
from importlib import metadata as importlib_metadata
from importlib.util import find_spec
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time
import zipfile
from urllib.error import HTTPError, URLError
from urllib.parse import parse_qs, urlencode, urlparse
from urllib.request import Request, urlopen

try:
    from .env_compat import (
        TransportSecurityError,
        require_secure_bearer_transport,
        value as env_value,
    )
except ImportError:
    try:
        from scripts.env_compat import (
            TransportSecurityError,
            require_secure_bearer_transport,
            value as env_value,
        )
    except ImportError:  # direct script execution
        from env_compat import (
            TransportSecurityError,
            require_secure_bearer_transport,
            value as env_value,
        )

try:
    import yaml
except ImportError as exc:  # pragma: no cover - environment error
    raise SystemExit("PyYAML is required: python -m pip install pyyaml") from exc


REPO_ROOT = Path(__file__).resolve().parents[1]
RAW_ENV = "DSM_RAW_ROOT"
LEGACY_RAW_ENV = "IVINS_RAW_ROOT"
SERVER_ENV = "DSM_SERVER_URL"
LEGACY_SERVER_ENV = "IVINS_DATASET_SERVER_URL"
TOKEN_ENV = "DSM_SERVER_TOKEN"
LEGACY_TOKEN_ENV = "IVINS_DATASET_SERVER_TOKEN"
FORMATS = {"rosbag": ("ros_bag", "data.bag"), "rosbag2": ("ros_bag2", "data")}
CONVERSIONS = {("rosbag", "rosbag2"): "rosbags"}
ROSBAGS_REQUIREMENT = "rosbags==0.11.3"
FETCHABLE_STATUS = "verified"
RESOLVABLE_STATUS = "resolvable"
ONEDRIVE_TOKEN_ENV = "DSM_ONEDRIVE_TOKEN"
LEGACY_ONEDRIVE_TOKEN_ENV = "IVINS_ONEDRIVE_TOKEN"
ONEDRIVE_API_ENV = "DSM_ONEDRIVE_API_ROOT"
LEGACY_ONEDRIVE_API_ENV = "IVINS_ONEDRIVE_API_ROOT"
ONEDRIVE_API_DEFAULT = "https://graph.microsoft.com/v1.0"
GOOGLE_API_KEY_ENV = "DSM_GOOGLE_DRIVE_API_KEY"
LEGACY_GOOGLE_API_KEY_ENV = "IVINS_GOOGLE_DRIVE_API_KEY"
GOOGLE_TOKEN_ENV = "DSM_GOOGLE_DRIVE_TOKEN"
LEGACY_GOOGLE_TOKEN_ENV = "IVINS_GOOGLE_DRIVE_TOKEN"
GOOGLE_API_ENV = "DSM_GOOGLE_DRIVE_API_ROOT"
LEGACY_GOOGLE_API_ENV = "IVINS_GOOGLE_DRIVE_API_ROOT"
GOOGLE_API_DEFAULT = "https://www.googleapis.com/drive/v3"
PROBE_BYTES = 64 * 1024
PROBE_TIMEOUT_SECONDS = 5
PROBE_BATCH_SIZE = 4
CACHE_TTL_SECONDS = 24 * 60 * 60
README_TEXT = """# iVINS MAV raw-data catalog

This directory stores only dataset artifacts downloaded from verified direct
external catalog URLs. It is managed by `scripts/raw_catalog.py`; do not place
locally produced or manually added files here or commit it into the catalog.

Layout:

    datasets/<dataset-family>/<standard-id>/rosbag/data.bag
    datasets/<dataset-family>/<standard-id>/rosbag2/data/{metadata.yaml,data.db3}
    index.json
    performance-cache.json

`index.json` records provenance and checksums for locally available artifacts.
`performance-cache.json` is disposable local probe history. Existing artifact
files are never overwritten by the catalog tool.
"""


class CatalogError(RuntimeError):
    """A user-facing catalog error."""


class CandidateError(CatalogError):
    """A source candidate failed without publishing an artifact."""


def raw_root(args: argparse.Namespace) -> Path:
    value = args.raw_root or env_value(RAW_ENV, LEGACY_RAW_ENV)
    return Path(value).expanduser().resolve() if value else REPO_ROOT


def catalog_root(args: argparse.Namespace) -> Path:
    return Path(args.catalog_root).expanduser().resolve() if args.catalog_root else REPO_ROOT


def load_catalog(root: Path) -> dict[str, dict[str, object]]:
    generated = root / "catalog.json"
    if generated.exists():
        snapshot = json.loads(generated.read_text(encoding="utf-8"))
        if snapshot.get("schema_version") != "1.0":
            raise CatalogError("unsupported generated catalog schema_version")
        entries = {}
        for dataset in snapshot.get("datasets", []):
            formats = {item["format"]: item for item in dataset.get("artifacts", [])}
            entries[dataset["id"]] = {
                "dataset": dataset.get("family", "unknown"),
                "technical_id": dataset.get("recording", {}).get("name", dataset["id"]),
                "standard_id": dataset["id"],
                "server_dataset": dataset,
                "ros_bag": formats.get("rosbag"),
                "ros_bag2": formats.get("rosbag2"),
            }
        return entries
    entries: dict[str, dict[str, object]] = {}
    for manifest_path in sorted((root / "datasets").glob("**/manifest.yaml")):
        data = yaml.safe_load(manifest_path.read_text(encoding="utf-8"))
        defaults = data.get("download_formats") or {}
        for recording in data.get("recordings") or []:
            standard_id = recording.get("standard_id")
            if not standard_id:
                continue
            if standard_id in entries:
                raise CatalogError(f"duplicate standard_id in catalog: {standard_id}")
            entries[standard_id] = {
                "dataset": data["dataset"],
                "technical_id": recording["id"],
                "standard_id": standard_id,
                "source": data.get("source"),
                "ros_bag": recording.get("ros_bag", defaults.get("ros_bag")),
                "ros_bag2": recording.get("ros_bag2", defaults.get("ros_bag2")),
            }
    return entries


def index_path(root: Path) -> Path:
    return root / ".ivins-artifacts.json" if root == REPO_ROOT else root / "index.json"


def cache_path(root: Path) -> Path:
    return root / "performance-cache.json"


def load_json_state(path: Path, member: str) -> dict[str, object]:
    if not path.exists():
        return {"schema_version": 1, member: {}}
    data = json.loads(path.read_text(encoding="utf-8"))
    if data.get("schema_version") != 1 or not isinstance(data.get(member), dict):
        raise CatalogError(f"invalid local catalog state: {path}")
    return data


def load_index(root: Path) -> dict[str, object]:
    return load_json_state(index_path(root), "artifacts")


def load_cache(root: Path) -> dict[str, object]:
    return load_json_state(cache_path(root), "sources")


def atomic_write_json(path: Path, value: dict[str, object]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary_name = tempfile.mkstemp(prefix=f".{path.name}.", suffix=".tmp", dir=path.parent)
    temporary = Path(temporary_name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as stream:
            json.dump(value, stream, indent=2, sort_keys=True)
            stream.write("\n")
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


def init_catalog(root: Path) -> None:
    root.mkdir(parents=True, exist_ok=True)
    (root / "datasets").mkdir(exist_ok=True)
    readme = root / "README.md"
    if not readme.exists():
        readme.write_text(README_TEXT, encoding="utf-8", newline="\n")
    if not index_path(root).exists():
        atomic_write_json(index_path(root), {"schema_version": 1, "artifacts": {}})


def format_metadata(entry: dict[str, object], requested_format: str) -> dict[str, object]:
    manifest_key, _ = FORMATS[requested_format]
    value = entry.get(manifest_key)
    if not isinstance(value, dict):
        raise CatalogError(f"{entry['standard_id']} has no {requested_format} metadata")
    return value


def artifact_path(root: Path, entry: dict[str, object], requested_format: str) -> Path:
    _, filename = FORMATS[requested_format]
    if root == REPO_ROOT:
        return (
            root / "datasets" / str(entry["dataset"]) / "artifacts"
            / str(entry["standard_id"]) / requested_format / filename
        )
    return root / "datasets" / str(entry["dataset"]) / str(entry["standard_id"]) / requested_format / filename


def direct_artifact_path(root: Path, entry: dict[str, object], requested_format: str) -> Path:
    if requested_format == "rosbag2":
        return artifact_path(root, entry, requested_format).parent / "data.db3"
    return artifact_path(root, entry, requested_format)


def artifact_exists(path: Path, requested_format: str) -> bool:
    return path.is_file() if requested_format == "rosbag" else path.is_dir()


def available_artifact_path(
    root: Path, entry: dict[str, object], requested_format: str
) -> Path | None:
    converted_or_regular = artifact_path(root, entry, requested_format)
    if artifact_exists(converted_or_regular, requested_format):
        return converted_or_regular
    direct = direct_artifact_path(root, entry, requested_format)
    return direct if direct.is_file() else None


def hash_directory(path: Path) -> tuple[str, int]:
    """Hash a directory deterministically, including relative names and file bytes."""
    digest = hashlib.sha256()
    size = 0
    files = sorted(item for item in path.rglob("*") if item.is_file())
    if not files:
        raise CatalogError(f"conversion produced no files: {path}")
    for item in files:
        relative = item.relative_to(path).as_posix().encode("utf-8")
        digest.update(len(relative).to_bytes(8, "big"))
        digest.update(relative)
        with item.open("rb") as stream:
            while chunk := stream.read(1024 * 1024):
                digest.update(chunk)
                size += len(chunk)
    return digest.hexdigest(), size


def unavailable_message(entry: dict[str, object], requested_format: str, metadata: dict[str, object]) -> str:
    status = metadata.get("status", "missing")
    source = metadata.get("url") or (entry.get("source") or {}).get("url")
    suffix = f"; source: {source}" if source else ""
    return f"{entry['standard_id']} {requested_format} is {status}{suffix}"


def catalog_sources(metadata: dict[str, object]) -> list[str]:
    result = [metadata.get("url")] + list(metadata.get("mirrors") or [])
    return list(dict.fromkeys(value for value in result if isinstance(value, str)))


def onedrive_share_id(share_url: str) -> str:
    encoded = base64.urlsafe_b64encode(share_url.encode("utf-8")).decode("ascii").rstrip("=")
    return "u!" + encoded


def api_json(url: str, headers: dict[str, str], service: str) -> dict[str, object]:
    request = Request(
        url,
        headers={
            "Accept": "application/json",
            "User-Agent": "datasetsmanager-client/1",
            **headers,
        },
    )
    try:
        with urlopen(request, timeout=PROBE_TIMEOUT_SECONDS) as response:
            if response.headers.get_content_type() != "application/json":
                raise CandidateError(f"{service} API returned {response.headers.get_content_type()}")
            value = json.load(response)
    except HTTPError as exc:
        if exc.code in {401, 403}:
            raise CandidateError(
                f"{service} API rejected the supplied credentials"
            ) from exc
        raise CandidateError(f"{service} API HTTP {exc.code}") from exc
    except (URLError, TimeoutError, OSError, ValueError) as exc:
        raise CandidateError(f"{service} API request failed: {exc}") from exc
    if not isinstance(value, dict):
        raise CandidateError(f"{service} API returned invalid JSON")
    return value


def graph_json(url: str, token: str) -> dict[str, object]:
    try:
        return api_json(url, {"Authorization": f"Bearer {token}"}, "OneDrive Graph")
    except CandidateError as exc:
        if "rejected the supplied credentials" in str(exc):
            raise CandidateError(
                f"OneDrive Graph access requires a valid {ONEDRIVE_TOKEN_ENV} bearer token"
            ) from exc
        raise


def resolve_onedrive_folder(
    resolver: dict[str, object],
    *,
    token: str | None = None,
    api_root: str | None = None,
) -> dict[str, object]:
    share_url = resolver.get("share_url")
    selector = resolver.get("selector")
    if not isinstance(share_url, str) or not isinstance(selector, str):
        raise CandidateError("OneDrive resolver requires share_url and selector")
    parts = [part for part in selector.replace("\\", "/").split("/") if part]
    if not parts or any(part in {".", ".."} for part in parts):
        raise CandidateError("OneDrive selector must be a safe relative path")
    token = token or env_value(ONEDRIVE_TOKEN_ENV, LEGACY_ONEDRIVE_TOKEN_ENV)
    if not token:
        raise CandidateError(
            f"OneDrive Graph resolution requires {ONEDRIVE_TOKEN_ENV}; anonymous access is unsupported"
        )
    api_root = (api_root or env_value(ONEDRIVE_API_ENV, LEGACY_ONEDRIVE_API_ENV) or ONEDRIVE_API_DEFAULT).rstrip("/")
    root = graph_json(f"{api_root}/shares/{onedrive_share_id(share_url)}/driveItem", token)
    item_id = root.get("id")
    drive_id = (root.get("parentReference") or {}).get("driveId")
    if not isinstance(item_id, str) or not isinstance(drive_id, str):
        raise CandidateError("OneDrive shared root lacks drive/item identifiers")
    item = root
    for part in parts:
        children = graph_json(f"{api_root}/drives/{drive_id}/items/{item_id}/children", token)
        matches = [
            child for child in children.get("value", [])
            if isinstance(child, dict) and child.get("name") == part
        ]
        if len(matches) != 1:
            reason = "missing" if not matches else "ambiguous"
            raise CandidateError(f"OneDrive selector {selector!r} is {reason} at {part!r}")
        item = matches[0]
        item_id = item.get("id")
        if not isinstance(item_id, str):
            raise CandidateError(f"OneDrive item {part!r} has no id")
    download_url = item.get("@microsoft.graph.downloadUrl")
    size = item.get("size")
    if not isinstance(download_url, str) or not isinstance(item.get("file"), dict):
        raise CandidateError(f"OneDrive selector {selector!r} does not resolve to a downloadable file")
    if not parts[-1].lower().endswith(".bag") or item.get("name") != parts[-1]:
        raise CandidateError(f"OneDrive selector {selector!r} is not the requested ROS bag")
    if not isinstance(size, int) or size <= 0:
        raise CandidateError("OneDrive file metadata lacks a positive byte size")
    return {
        "source_kind": "onedrive-folder",
        "share_url": share_url,
        "selector": selector,
        "filename": item["name"],
        "size_bytes": size,
        "resolved_url": download_url,
        "request_headers": {},
    }


def resolve_onedrive_file(
    resolver: dict[str, object],
    *,
    token: str | None = None,
    api_root: str | None = None,
) -> dict[str, object]:
    share_url = resolver.get("share_url")
    if not isinstance(share_url, str):
        raise CandidateError("OneDrive file resolver requires share_url")
    token = token or env_value(ONEDRIVE_TOKEN_ENV, LEGACY_ONEDRIVE_TOKEN_ENV)
    if not token:
        raise CandidateError(
            f"OneDrive Graph resolution requires {ONEDRIVE_TOKEN_ENV}; anonymous access is unsupported"
        )
    api_root = (api_root or env_value(ONEDRIVE_API_ENV, LEGACY_ONEDRIVE_API_ENV) or ONEDRIVE_API_DEFAULT).rstrip("/")
    item = graph_json(f"{api_root}/shares/{onedrive_share_id(share_url)}/driveItem", token)
    filename = item.get("name")
    download_url = item.get("@microsoft.graph.downloadUrl")
    size = item.get("size")
    if not isinstance(item.get("file"), dict) or isinstance(item.get("folder"), dict):
        raise CandidateError("OneDrive file share does not resolve to a file")
    if not isinstance(filename, str) or not filename.lower().endswith(".bag"):
        raise CandidateError("OneDrive file share does not resolve to a ROS .bag filename")
    if not isinstance(download_url, str):
        raise CandidateError("OneDrive file metadata lacks a download URL")
    if not isinstance(size, int) or size <= 0:
        raise CandidateError("OneDrive file metadata lacks a positive byte size")
    return {
        "source_kind": "onedrive-file",
        "share_url": share_url,
        "selector": filename,
        "filename": filename,
        "size_bytes": size,
        "resolved_url": download_url,
        "request_headers": {},
    }


def google_drive_folder_id(share_url: str) -> str:
    parsed = urlparse(share_url)
    if parsed.scheme != "https" or parsed.netloc not in {"drive.google.com", "docs.google.com"}:
        raise CandidateError("Google Drive share URL must use drive.google.com or docs.google.com")
    parts = [part for part in parsed.path.split("/") if part]
    if "folders" in parts:
        index = parts.index("folders")
        if index + 1 < len(parts) and parts[index + 1]:
            return parts[index + 1]
    query_id = parse_qs(parsed.query).get("id", [])
    if len(query_id) == 1 and query_id[0]:
        return query_id[0]
    raise CandidateError("Google Drive folder URL does not contain a folder ID")


def resolve_google_drive_folder(
    resolver: dict[str, object],
    *,
    api_key: str | None = None,
    token: str | None = None,
    api_root: str | None = None,
) -> dict[str, object]:
    share_url = resolver.get("share_url")
    selector = resolver.get("selector")
    if not isinstance(share_url, str) or not isinstance(selector, str):
        raise CandidateError("Google Drive resolver requires share_url and selector")
    parts = [part for part in selector.replace("\\", "/").split("/") if part]
    if not parts or any(part in {".", ".."} for part in parts):
        raise CandidateError("Google Drive selector must be a safe relative path")
    folder_id = google_drive_folder_id(share_url)
    api_key = api_key or env_value(GOOGLE_API_KEY_ENV, LEGACY_GOOGLE_API_KEY_ENV)
    token = token or env_value(GOOGLE_TOKEN_ENV, LEGACY_GOOGLE_TOKEN_ENV)
    if not api_key and not token:
        raise CandidateError(
            f"Google Drive resolution requires {GOOGLE_API_KEY_ENV} for public metadata "
            f"or {GOOGLE_TOKEN_ENV} for OAuth access"
        )
    api_root = (api_root or env_value(GOOGLE_API_ENV, LEGACY_GOOGLE_API_ENV) or GOOGLE_API_DEFAULT).rstrip("/")
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    credential_query = {"key": api_key} if api_key else {}
    item = None
    parent_id = folder_id
    for position, part in enumerate(parts):
        matches = []
        page_token = None
        for _page in range(10):
            query = {
                "q": f"'{parent_id}' in parents and trashed = false",
                "fields": "nextPageToken,files(id,name,mimeType,size)",
                "pageSize": "1000",
                **credential_query,
            }
            if page_token:
                query["pageToken"] = page_token
            listing = api_json(f"{api_root}/files?{urlencode(query)}", headers, "Google Drive")
            matches.extend(
                child for child in listing.get("files", [])
                if isinstance(child, dict) and child.get("name") == part
            )
            page_token = listing.get("nextPageToken")
            if not page_token or len(matches) > 1:
                break
        else:
            raise CandidateError("Google Drive folder listing exceeded the 10-page safety limit")
        if len(matches) != 1:
            reason = "missing" if not matches else "ambiguous"
            raise CandidateError(f"Google Drive selector {selector!r} is {reason} at {part!r}")
        item = matches[0]
        is_final = position == len(parts) - 1
        if not is_final and item.get("mimeType") != "application/vnd.google-apps.folder":
            raise CandidateError(f"Google Drive selector segment {part!r} is not a folder")
        parent_id = item.get("id")
        if not isinstance(parent_id, str):
            raise CandidateError(f"Google Drive item {part!r} has no id")
    if item is None or item.get("mimeType") == "application/vnd.google-apps.folder":
        raise CandidateError(f"Google Drive selector {selector!r} is not a downloadable file")
    if item.get("name") != parts[-1] or not parts[-1].lower().endswith(".bag"):
        raise CandidateError(f"Google Drive selector {selector!r} is not the requested ROS bag")
    try:
        size = int(item["size"])
    except (KeyError, TypeError, ValueError) as exc:
        raise CandidateError("Google Drive file metadata lacks a positive byte size") from exc
    if size <= 0:
        raise CandidateError("Google Drive file metadata lacks a positive byte size")
    download_query = urlencode({"alt": "media", **credential_query})
    return {
        "source_kind": "google-drive-folder",
        "share_url": share_url,
        "selector": selector,
        "filename": item["name"],
        "size_bytes": size,
        "resolved_url": f"{api_root}/files/{item['id']}?{download_query}",
        "request_headers": headers,
    }


def resolve_source(metadata: dict[str, object]) -> dict[str, object]:
    resolver = metadata.get("resolver")
    if not isinstance(resolver, dict):
        raise CandidateError("source has no supported resolver metadata")
    if resolver.get("kind") == "onedrive-folder":
        return resolve_onedrive_folder(resolver)
    if resolver.get("kind") == "onedrive-file":
        return resolve_onedrive_file(resolver)
    if resolver.get("kind") == "google-drive-folder":
        return resolve_google_drive_folder(resolver)
    raise CandidateError(f"unsupported source resolver: {resolver.get('kind')}")


def redacted_url(value: str) -> str:
    parsed = urlparse(value)
    return f"{parsed.scheme}://{parsed.netloc}/<temporary-download-url>"


def source_state(entry: dict[str, object], requested_format: str, root: Path) -> dict[str, object]:
    metadata = format_metadata(entry, requested_format)
    candidates = catalog_sources(metadata)
    cache = load_cache(root)["sources"]
    now = time.time()
    recent = []
    for url in candidates:
        record = cache.get(url)
        if isinstance(record, dict) and now - float(record.get("updated_at", 0)) <= CACHE_TTL_SECONDS:
            recent.append({"url": url, **record})
    recent.sort(key=lambda item: (not bool(item.get("success")), float(item.get("seconds", float("inf")))))
    return {
        "standard_id": entry["standard_id"],
        "format": requested_format,
        "status": metadata.get("status"),
        "canonical": metadata.get("url"),
        "mirrors": metadata.get("mirrors") or [],
        "selection": "automatic-fastest",
        "probe_batch_size": PROBE_BATCH_SIZE,
        "recent_cache": recent,
    }


def expected_size(metadata: dict[str, object]) -> int | None:
    for key in ("size_bytes", "content_length"):
        value = metadata.get(key)
        if isinstance(value, int) and value >= 0:
            return value
    return None


def probe_candidate(
    source_url: str, expected: int | None, request_headers: dict[str, str] | None = None
) -> dict[str, object]:
    started = time.monotonic()
    request = Request(
        source_url,
        headers={
            "User-Agent": "datasetsmanager-client/1",
            "Range": f"bytes=0-{PROBE_BYTES - 1}",
            "Accept-Encoding": "identity",
            **(request_headers or {}),
        },
    )
    try:
        response = urlopen(request, timeout=PROBE_TIMEOUT_SECONDS)
        with response:
            content_type = response.headers.get_content_type()
            if content_type in {"text/html", "application/xhtml+xml"}:
                raise CandidateError("returned an HTML landing page")
            if response.status not in {200, 206}:
                raise CandidateError(f"unexpected HTTP status {response.status}")
            content_range = response.headers.get("Content-Range")
            content_length = response.headers.get("Content-Length")
            advertised = None
            if content_range and "/" in content_range:
                total = content_range.rsplit("/", 1)[1]
                advertised = int(total) if total.isdigit() else None
            elif response.status == 200 and content_length and content_length.isdigit():
                advertised = int(content_length)
            if expected is not None and advertised is not None and advertised != expected:
                raise CandidateError(f"size mismatch: expected {expected}, server reports {advertised}")
            sample = response.read(PROBE_BYTES)
            if not sample:
                raise CandidateError("empty response")
            if sample.lstrip().lower().startswith((b"<!doctype html", b"<html")):
                raise CandidateError("response body is HTML")
    except (HTTPError, URLError, TimeoutError, OSError, ValueError) as exc:
        raise CandidateError(str(exc)) from exc
    seconds = max(time.monotonic() - started, 0.000001)
    return {
        "url": source_url,
        "success": True,
        "seconds": seconds,
        "sample_bytes": len(sample),
        "bytes_per_second": len(sample) / seconds,
        "advertised_size": advertised,
    }


def probe_batch(
    urls: list[str], expected: int | None, request_headers: dict[str, str] | None = None
) -> list[dict[str, object]]:
    results = []
    with ThreadPoolExecutor(max_workers=min(PROBE_BATCH_SIZE, len(urls))) as executor:
        futures = {
            executor.submit(probe_candidate, url, expected, request_headers): url for url in urls
        }
        for future in as_completed(futures):
            url = futures[future]
            try:
                results.append(future.result())
            except CandidateError as exc:
                results.append({"url": url, "success": False, "error": str(exc)})
    return results


def update_cache(root: Path, results: list[dict[str, object]]) -> None:
    cache = load_cache(root)
    timestamp = time.time()
    for result in results:
        cache["sources"][result["url"]] = {**result, "updated_at": timestamp}
        cache["sources"][result["url"]].pop("url", None)
    atomic_write_json(cache_path(root), cache)


def candidate_batches(candidates: list[str], root: Path) -> list[list[str]]:
    if len(candidates) <= PROBE_BATCH_SIZE:
        return [candidates]
    cache = load_cache(root)["sources"]
    now = time.time()
    fresh_successes = [
        url for url in candidates
        if isinstance(cache.get(url), dict)
        and cache[url].get("success")
        and now - float(cache[url].get("updated_at", 0)) <= CACHE_TTL_SECONDS
    ]
    fresh_successes.sort(key=lambda url: float(cache[url].get("seconds", float("inf"))))
    prioritized = fresh_successes + [url for url in candidates if url not in fresh_successes]
    return [prioritized[index:index + PROBE_BATCH_SIZE] for index in range(0, len(prioritized), PROBE_BATCH_SIZE)]


def ranked_viable(results: list[dict[str, object]]) -> list[str]:
    viable = [item for item in results if item.get("success")]
    viable.sort(key=lambda item: (-float(item.get("bytes_per_second", 0)), float(item["seconds"])))
    return [str(item["url"]) for item in viable]


def download_candidate(
    destination: Path,
    source_url: str,
    expected: int | None,
    request_headers: dict[str, str] | None = None,
) -> tuple[str, int, float]:
    fd, temporary_name = tempfile.mkstemp(prefix=".download.", suffix=".part", dir=destination.parent)
    temporary = Path(temporary_name)
    digest = hashlib.sha256()
    size = 0
    started = time.monotonic()
    try:
        with os.fdopen(fd, "wb") as output:
            request = Request(
                source_url,
                headers={
                    "User-Agent": "datasetsmanager-client/1",
                    "Accept-Encoding": "identity",
                    **(request_headers or {}),
                },
            )
            try:
                response = urlopen(request, timeout=60)
            except (HTTPError, URLError, TimeoutError) as exc:
                raise CandidateError(f"{source_url}: {exc}") from exc
            with response:
                content_type = response.headers.get_content_type()
                if content_type in {"text/html", "application/xhtml+xml"}:
                    raise CandidateError(f"{source_url}: returned an HTML landing page")
                while True:
                    try:
                        chunk = response.read(1024 * 1024)
                    except (HTTPError, URLError, TimeoutError, OSError) as exc:
                        raise CandidateError(f"{source_url}: {exc}") from exc
                    if not chunk:
                        break
                    output.write(chunk)
                    digest.update(chunk)
                    size += len(chunk)
            if expected is not None and size != expected:
                raise CandidateError(f"{source_url}: downloaded {size} bytes; expected {expected}")
            output.flush()
            os.fsync(output.fileno())
        try:
            os.link(temporary, destination)
        except FileExistsError as exc:
            raise CatalogError(f"artifact appeared during download; refusing to overwrite: {destination}") from exc
        temporary.unlink()
        return digest.hexdigest(), size, max(time.monotonic() - started, 0.000001)
    finally:
        temporary.unlink(missing_ok=True)


def fetch(entry: dict[str, object], requested_format: str, root: Path) -> dict[str, object]:
    metadata = format_metadata(entry, requested_format)
    status = metadata.get("status")
    if status not in {FETCHABLE_STATUS, RESOLVABLE_STATUS}:
        if ("rosbag", requested_format) in CONVERSIONS:
            return convert_from_alternate(entry, "rosbag", requested_format, root)
        raise CatalogError(unavailable_message(entry, requested_format, metadata))
    resolved = None
    if status == RESOLVABLE_STATUS:
        try:
            resolved = resolve_source(metadata)
        except CandidateError as exc:
            raise CatalogError(str(exc)) from exc
        candidates = [str(resolved["resolved_url"])]
    else:
        candidates = catalog_sources(metadata)
    if not candidates:
        raise CatalogError(f"{entry['standard_id']} {requested_format} has no direct URL")

    init_catalog(root)
    destination = direct_artifact_path(root, entry, requested_format)
    if destination.exists():
        raise CatalogError(f"artifact already exists; refusing to overwrite: {destination}")
    destination.parent.mkdir(parents=True, exist_ok=True)
    failures = []
    selected_url = digest = None
    size = 0
    expected = int(resolved["size_bytes"]) if resolved is not None else expected_size(metadata)
    request_headers = resolved.get("request_headers", {}) if resolved is not None else {}
    attempted = set()
    for batch in candidate_batches(candidates, root):
        probe_results = probe_batch(batch, expected, request_headers)
        update_cache(root, probe_results)
        for source_url in ranked_viable(probe_results):
            attempted.add(source_url)
            try:
                digest, size, seconds = download_candidate(
                    destination, source_url, expected, request_headers
                )
                selected_url = source_url
                update_cache(root, [{"url": source_url, "success": True, "seconds": seconds, "bytes_per_second": size / seconds, "sample_bytes": size}])
                break
            except CandidateError as exc:
                failures.append(str(exc))
                update_cache(root, [{"url": source_url, "success": False, "error": str(exc)}])
        if selected_url is not None:
            break
        failures.extend(
            f"{item['url']}: {item.get('error', 'probe failed')}"
            for item in probe_results if not item.get("success")
        )
    if selected_url is None or digest is None:
        unattempted = [url for url in candidates if url not in attempted]
        detail = " | ".join(failures) or f"no viable source among: {', '.join(unattempted)}"
        raise CatalogError("all verified sources failed: " + detail)

    index = load_index(root)
    key = f"{entry['standard_id']}:{requested_format}"
    relative = destination.relative_to(root).as_posix()
    index["artifacts"][key] = {
        "dataset": entry["dataset"],
        "technical_id": entry["technical_id"],
        "standard_id": entry["standard_id"],
        "format": requested_format,
        "path": relative,
        "source_url": resolved["share_url"] if resolved is not None else selected_url,
        "fetched_at": datetime.now(timezone.utc).isoformat(),
        "sha256": digest,
        "size_bytes": size,
    }
    if resolved is not None:
        index["artifacts"][key].update(
            {
                "source_kind": resolved["source_kind"],
                "selected_relative_path": resolved["selector"],
                "resolved_url": redacted_url(selected_url),
            }
        )
    atomic_write_json(index_path(root), index)
    return index["artifacts"][key]


def rosbags_converter() -> tuple[list[str], str, str]:
    """Return an argv prefix, version, and safe command description."""
    try:
        available = find_spec("rosbags.convert") is not None
    except (ImportError, ModuleNotFoundError, ValueError):
        available = False
    if not available:
        raise CatalogError(
            "ROS1 to rosbag2 conversion requires the pinned converter "
            f"{ROSBAGS_REQUIREMENT}; install it with: "
            f"{sys.executable} -m pip install {ROSBAGS_REQUIREMENT}"
        )
    try:
        version = importlib_metadata.version("rosbags")
    except importlib_metadata.PackageNotFoundError as exc:
        raise CatalogError(
            f"ROS1 to rosbag2 conversion requires {ROSBAGS_REQUIREMENT}"
        ) from exc
    command = f"{Path(sys.executable).name} -m rosbags.convert --src <source> --dst <temporary-output> --dst-storage sqlite3"
    return [sys.executable, "-m", "rosbags.convert"], version, command


def convert_rosbag_to_rosbag2(
    entry: dict[str, object], root: Path, source: Path
) -> dict[str, object]:
    destination = artifact_path(root, entry, "rosbag2")
    existing = available_artifact_path(root, entry, "rosbag2")
    if existing is not None or destination.exists():
        raise CatalogError(f"artifact already exists; refusing to overwrite: {existing or destination}")
    destination.parent.mkdir(parents=True, exist_ok=True)
    argv_prefix, converter_version, safe_command = rosbags_converter()
    temporary_root = Path(tempfile.mkdtemp(prefix=".convert.", dir=destination.parent))
    staged = temporary_root / "data"
    started = time.monotonic()
    converted_at = datetime.now(timezone.utc).isoformat()
    try:
        command = [
            *argv_prefix,
            "--src",
            str(source),
            "--dst",
            str(staged),
            "--dst-storage",
            "sqlite3",
        ]
        try:
            completed = subprocess.run(
                command,
                check=False,
                capture_output=True,
                text=True,
            )
        except OSError as exc:
            raise CatalogError(f"failed to start rosbags converter: {exc}") from exc
        if completed.returncode:
            detail = (completed.stderr or completed.stdout or "no diagnostic output").strip()
            raise CatalogError(
                f"rosbags conversion failed with exit code {completed.returncode}: {detail}"
            )
        metadata_path = staged / "metadata.yaml"
        databases = sorted(staged.glob("*.db3"))
        if not metadata_path.is_file() or not databases:
            raise CatalogError(
                "rosbags conversion did not produce a valid sqlite3 rosbag2 directory "
                "(metadata.yaml and at least one .db3 file are required)"
            )
        digest, size = hash_directory(staged)
        try:
            os.rename(staged, destination)
        except FileExistsError as exc:
            raise CatalogError(
                f"artifact appeared during conversion; refusing to overwrite: {destination}"
            ) from exc
        except OSError as exc:
            if destination.exists():
                raise CatalogError(
                    f"artifact appeared during conversion; refusing to overwrite: {destination}"
                ) from exc
            raise
    finally:
        shutil.rmtree(temporary_root, ignore_errors=True)

    index = load_index(root)
    source_key = f"{entry['standard_id']}:rosbag"
    source_record = index["artifacts"].get(source_key, {})
    record = {
        "dataset": entry["dataset"],
        "technical_id": entry["technical_id"],
        "standard_id": entry["standard_id"],
        "format": "rosbag2",
        "path": destination.relative_to(root).as_posix(),
        "source_standard_id": entry["standard_id"],
        "source_format": "rosbag",
        "source_path": source.relative_to(root).as_posix(),
        "source_sha256": source_record.get("sha256"),
        "source_catalog_status": format_metadata(entry, "rosbag").get("status"),
        "target_catalog_status": format_metadata(entry, "rosbag2").get("status"),
        "source_kind": "conversion",
        "converter": "rosbags",
        "converter_version": converter_version,
        "converter_command": safe_command,
        "converted_at": converted_at,
        "conversion_seconds": max(time.monotonic() - started, 0.000001),
        "sha256": digest,
        "hash_kind": "sha256-directory-v1",
        "size_bytes": size,
    }
    index["artifacts"][f"{entry['standard_id']}:rosbag2"] = record
    atomic_write_json(index_path(root), index)
    return record


def convert_from_alternate(
    entry: dict[str, object], source_format: str, requested_format: str, root: Path
) -> dict[str, object]:
    if (source_format, requested_format) not in CONVERSIONS:
        raise CatalogError(f"no supported conversion from {source_format} to {requested_format}")
    init_catalog(root)
    destination = artifact_path(root, entry, requested_format)
    existing = available_artifact_path(root, entry, requested_format)
    if existing is not None or destination.exists():
        raise CatalogError(f"artifact already exists; refusing to overwrite: {existing or destination}")
    source = artifact_path(root, entry, source_format)
    if not artifact_exists(source, source_format):
        source_metadata = format_metadata(entry, source_format)
        source_status = source_metadata.get("status")
        if source_status in {FETCHABLE_STATUS, RESOLVABLE_STATUS}:
            fetch(entry, source_format, root)
        else:
            raise CatalogError(
                f"{entry['standard_id']} {requested_format} is "
                f"{format_metadata(entry, requested_format).get('status', 'missing')} and can be "
                f"converted from {source_format}, but the source is not local and its catalog "
                f"status is {source_status}; make the source available first"
            )
    if requested_format == "rosbag2" and source_format == "rosbag":
        return convert_rosbag_to_rosbag2(entry, root, source)
    raise CatalogError(f"no converter implementation from {source_format} to {requested_format}")


def import_local(
    entry: dict[str, object], requested_format: str, root: Path, source: Path
) -> dict[str, object]:
    metadata = format_metadata(entry, requested_format)
    if metadata.get("status") != "local-import":
        raise CatalogError(f"{entry['standard_id']} {requested_format} is not registered for local import")
    source = source.expanduser().resolve()
    if requested_format != "rosbag" or source.suffix.lower() != ".bag":
        raise CatalogError("local import supports only --format rosbag with a .bag file")
    if not source.is_file():
        raise CatalogError(f"local import source is not a regular file: {source}")
    try:
        with source.open("rb"):
            pass
    except OSError as exc:
        raise CatalogError(f"local import source is not readable: {source}") from exc

    init_catalog(root)
    destination = artifact_path(root, entry, requested_format)
    if destination.exists():
        raise CatalogError(f"artifact already exists; refusing to overwrite: {destination}")
    destination.parent.mkdir(parents=True, exist_ok=True)
    source_size = source.stat().st_size
    if shutil.disk_usage(destination.parent).free < source_size:
        raise CatalogError(f"insufficient free space to copy {source_size} bytes")

    fd, temporary_name = tempfile.mkstemp(prefix=".import.", suffix=".part", dir=destination.parent)
    temporary = Path(temporary_name)
    digest = hashlib.sha256()
    size = 0
    try:
        with source.open("rb") as input_stream, os.fdopen(fd, "wb") as output_stream:
            while True:
                chunk = input_stream.read(1024 * 1024)
                if not chunk:
                    break
                output_stream.write(chunk)
                digest.update(chunk)
                size += len(chunk)
            output_stream.flush()
            os.fsync(output_stream.fileno())
        if size != source_size:
            raise CatalogError(f"local import copied {size} bytes; expected {source_size}")
        try:
            os.link(temporary, destination)
        except FileExistsError as exc:
            raise CatalogError(f"artifact appeared during import; refusing to overwrite: {destination}") from exc
        temporary.unlink()
    finally:
        temporary.unlink(missing_ok=True)

    index = load_index(root)
    key = f"{entry['standard_id']}:{requested_format}"
    index["artifacts"][key] = {
        "dataset": entry["dataset"],
        "technical_id": entry["technical_id"],
        "standard_id": entry["standard_id"],
        "format": requested_format,
        "path": destination.relative_to(root).as_posix(),
        "source_url": metadata.get("url"),
        "source_kind": "local-import",
        "local_import_source": str(source),
        "import_mode": "copied",
        "fetched_at": datetime.now(timezone.utc).isoformat(),
        "sha256": digest.hexdigest(),
        "size_bytes": size,
    }
    atomic_write_json(index_path(root), index)
    return index["artifacts"][key]


def local_status(entry: dict[str, object], requested_format: str, root: Path) -> dict[str, object]:
    metadata = format_metadata(entry, requested_format)
    path = available_artifact_path(root, entry, requested_format)
    return {
        "standard_id": entry["standard_id"],
        "dataset": entry["dataset"],
        "format": requested_format,
        "catalog_status": metadata.get("status"),
        "source_url": metadata.get("url"),
        "local_status": "available" if path is not None else "missing",
        "path": str(path) if path is not None else None,
    }


def get_entry(entries: dict[str, dict[str, object]], standard_id: str) -> dict[str, object]:
    try:
        return entries[standard_id]
    except KeyError as exc:
        raise CatalogError(f"unknown standard_id: {standard_id}") from exc


def server_url(args: argparse.Namespace) -> str:
    value = args.server_url or env_value(SERVER_ENV, LEGACY_SERVER_ENV, "")
    if not value:
        raise CatalogError(f"Dataset Server URL is required (--server-url or {SERVER_ENV})")
    return value.rstrip("/")


def server_request(
    url: str, method: str = "GET", payload: bytes | None = None,
    token: str | None = None, content_type: str = "application/json",
) -> tuple[object, dict[str, str]]:
    try:
        require_secure_bearer_transport(url, token)
    except TransportSecurityError as exc:
        raise CatalogError(str(exc)) from exc
    headers = {"Accept": "application/json"}
    if payload is not None:
        headers["Content-Type"] = content_type
    if token:
        headers["Authorization"] = f"Bearer {token}"
    request_value = Request(url, data=payload, headers=headers, method=method)
    try:
        with urlopen(request_value, timeout=60) as response:
            body = response.read()
            response_headers = dict(response.headers.items())
    except HTTPError as exc:
        body = exc.read()
        try:
            detail = json.loads(body).get("error", {})
            message = detail.get("message", str(exc))
        except (json.JSONDecodeError, AttributeError):
            message = str(exc)
        raise CatalogError(f"Dataset Server request failed ({exc.code}): {message}") from exc
    except URLError as exc:
        raise CatalogError(f"Dataset Server is unreachable: {exc.reason}") from exc
    if "application/json" in response_headers.get("Content-Type", ""):
        return json.loads(body), response_headers
    return body, response_headers


def fetch_from_server(
    args: argparse.Namespace, entry: dict[str, object], requested_format: str, root: Path
) -> dict[str, object]:
    dataset = entry.get("server_dataset", {})
    artifacts = [a for a in dataset.get("artifacts", []) if a.get("format") == requested_format]
    if not artifacts and requested_format == "rosbag2":
        if "rosbag2" not in dataset.get("derivable_formats", []):
            raise CatalogError(f"{entry['standard_id']} rosbag2 is neither published nor derivable")
        source = fetch_from_server(args, entry, "rosbag", root)
        return convert_rosbag_to_rosbag2(entry, root, root / source["path"])
    if not artifacts:
        raise CatalogError(f"{entry['standard_id']} {requested_format} is not published")
    artifact = sorted(artifacts, key=lambda item: item["version"])[-1]
    destination = artifact_path(root, entry, requested_format)
    existing = available_artifact_path(root, entry, requested_format)
    if existing is not None or destination.exists():
        raise CatalogError(f"artifact already exists; refusing to overwrite: {existing or destination}")
    download_url = str(artifact["download_url"])
    url = download_url if download_url.startswith(("http://", "https://")) else server_url(args) + download_url
    destination.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary_name = tempfile.mkstemp(prefix=".download.", dir=destination.parent)
    temporary = Path(temporary_name)
    digest, count = hashlib.sha256(), 0
    try:
        request_headers = {"Accept": "application/octet-stream"}
        token = env_value(TOKEN_ENV, LEGACY_TOKEN_ENV)
        if token:
            try:
                require_secure_bearer_transport(url, token)
            except TransportSecurityError as exc:
                raise CatalogError(str(exc)) from exc
            request_headers["Authorization"] = f"Bearer {token}"
        request_value = Request(url, headers=request_headers)
        with os.fdopen(fd, "wb") as stream, urlopen(request_value, timeout=60) as response:
            while True:
                chunk = response.read(1024 * 1024)
                if not chunk:
                    break
                count += len(chunk)
                digest.update(chunk)
                stream.write(chunk)
            stream.flush()
            os.fsync(stream.fileno())
        actual = digest.hexdigest()
        if count != artifact["size"] or actual != artifact["sha256"]:
            raise CatalogError("Dataset Server artifact size/SHA-256 verification failed")
        if requested_format == "rosbag":
            os.replace(temporary, destination)
        else:
            temporary_dir = Path(tempfile.mkdtemp(prefix=".rosbag2.", dir=destination.parent))
            unpacked = temporary_dir / "data"
            unpacked.mkdir()
            with zipfile.ZipFile(temporary) as value:
                for member in value.infolist():
                    target = (unpacked / member.filename).resolve()
                    try:
                        target.relative_to(unpacked.resolve())
                    except ValueError as exc:
                        raise CatalogError("unsafe path in rosbag2 archive") from exc
                value.extractall(unpacked)
            os.replace(unpacked, destination)
            shutil.rmtree(temporary_dir, ignore_errors=True)
    except (HTTPError, URLError) as exc:
        raise CatalogError(f"Dataset Server download failed: {exc}") from exc
    finally:
        temporary.unlink(missing_ok=True)
    index = load_index(root)
    result = {
        "dataset": entry["dataset"], "standard_id": entry["standard_id"],
        "format": requested_format, "version": artifact["version"],
        "path": destination.relative_to(root).as_posix(), "source_kind": "dataset-server",
        "source_url": redacted_url(url), "sha256": actual, "size_bytes": count,
        "fetched_at": datetime.now(timezone.utc).isoformat(),
    }
    index["artifacts"][f"{entry['standard_id']}:{requested_format}"] = result
    atomic_write_json(index_path(root), index)
    return result


def upload_file(url: str, source: Path, token: str) -> dict[str, object]:
    try:
        require_secure_bearer_transport(url, token)
    except TransportSecurityError as exc:
        raise CatalogError(str(exc)) from exc
    parsed = urlparse(url)
    connection_type = http.client.HTTPSConnection if parsed.scheme == "https" else http.client.HTTPConnection
    connection = connection_type(parsed.hostname, parsed.port, timeout=60)
    path = parsed.path + (f"?{parsed.query}" if parsed.query else "")
    connection.putrequest("PUT", path)
    connection.putheader("Authorization", f"Bearer {token}")
    connection.putheader("Content-Type", "application/octet-stream")
    connection.putheader("Content-Length", str(source.stat().st_size))
    connection.endheaders()
    with source.open("rb") as stream:
        while True:
            chunk = stream.read(1024 * 1024)
            if not chunk:
                break
            connection.send(chunk)
    response = connection.getresponse()
    body = response.read()
    connection.close()
    value = json.loads(body)
    if response.status >= 400:
        detail = value.get("error", {})
        raise CatalogError(
            f"Dataset Server request failed ({response.status}): "
            f"{detail.get('message', response.reason)}"
        )
    return value


def publish_to_server(args: argparse.Namespace) -> dict[str, object]:
    token = env_value(TOKEN_ENV, LEGACY_TOKEN_ENV, "")
    if not token:
        raise CatalogError(f"publisher credential is required in {TOKEN_ENV}")
    source = Path(args.path).expanduser().resolve()
    if not source.exists():
        raise CatalogError(f"publish path does not exist: {source}")
    metadata_value = json.loads(Path(args.metadata).read_text(encoding="utf-8"))
    cleanup = None
    if source.is_dir():
        fd, archive_name = tempfile.mkstemp(suffix=".zip")
        os.close(fd)
        cleanup = Path(archive_name)
        with zipfile.ZipFile(cleanup, "w", zipfile.ZIP_DEFLATED) as archive:
            for path in sorted(source.rglob("*")):
                if path.is_file():
                    archive.write(path, path.relative_to(source).as_posix())
        source = cleanup
    try:
        size = source.stat().st_size
        digest = hashlib.sha256()
        with source.open("rb") as stream:
            for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                digest.update(chunk)
        sha = digest.hexdigest()
        body = json.dumps({
            "dataset_id": args.standard_id, "format": args.format, "version": args.version,
            "size": size, "sha256": sha, "metadata": metadata_value,
        }).encode()
        created, _ = server_request(server_url(args) + "/v1/uploads", "POST", body, token)
        upload_id = created["upload_id"]
        verified = upload_file(
            server_url(args) + f"/v1/uploads/{upload_id}/content", source, token
        )
        published, _ = server_request(
            server_url(args) + f"/v1/uploads/{upload_id}/publish", "POST", b"{}", token
        )
        return {**published, "verified_sha256": verified["sha256"]}
    finally:
        if cleanup:
            cleanup.unlink(missing_ok=True)


def command_init(args: argparse.Namespace, entries: dict[str, dict[str, object]]) -> int:
    del entries
    root = raw_root(args)
    init_catalog(root)
    print(json.dumps({"status": "initialized", "raw_root": str(root)}, sort_keys=True))
    return 0


def command_fetch(args: argparse.Namespace, entries: dict[str, dict[str, object]]) -> int:
    entry = get_entry(entries, args.standard_id)
    result = (
        fetch_from_server(args, entry, args.format, raw_root(args))
        if entry.get("server_dataset") else fetch(entry, args.format, raw_root(args))
    )
    print(json.dumps(result, sort_keys=True))
    return 0


def command_publish(args: argparse.Namespace, entries: dict[str, dict[str, object]]) -> int:
    del entries
    print(json.dumps(publish_to_server(args), sort_keys=True))
    return 0


def command_import_local(args: argparse.Namespace, entries: dict[str, dict[str, object]]) -> int:
    result = import_local(
        get_entry(entries, args.standard_id), args.format, raw_root(args), Path(args.path)
    )
    print(json.dumps(result, sort_keys=True))
    return 0


def command_resolve(args: argparse.Namespace, entries: dict[str, dict[str, object]]) -> int:
    result = local_status(get_entry(entries, args.standard_id), args.format, raw_root(args))
    print(json.dumps(result, sort_keys=True))
    return 0 if result["local_status"] == "available" else 3


def command_list(args: argparse.Namespace, entries: dict[str, dict[str, object]]) -> int:
    root = raw_root(args)
    results = [local_status(entry, requested_format, root) for entry in entries.values() for requested_format in FORMATS]
    print(json.dumps(results, indent=2, sort_keys=True))
    return 0


def command_sources(args: argparse.Namespace, entries: dict[str, dict[str, object]]) -> int:
    result = source_state(get_entry(entries, args.standard_id), args.format, raw_root(args))
    print(json.dumps(result, indent=2, sort_keys=True))
    return 0


def command_resolve_source(args: argparse.Namespace, entries: dict[str, dict[str, object]]) -> int:
    entry = get_entry(entries, args.standard_id)
    metadata = format_metadata(entry, args.format)
    try:
        result = resolve_source(metadata)
    except CandidateError as exc:
        raise CatalogError(str(exc)) from exc
    safe_result = {**result, "resolved_url": redacted_url(str(result["resolved_url"]))}
    print(json.dumps(safe_result, indent=2, sort_keys=True))
    return 0


def add_entry_format_arguments(command: argparse.ArgumentParser) -> None:
    command.add_argument("standard_id")
    command.add_argument("--format", choices=FORMATS, required=True)


def parser() -> argparse.ArgumentParser:
    result = argparse.ArgumentParser(description=__doc__)
    result.add_argument("--raw-root", help=f"expert/test artifact root (default: repository; env: {RAW_ENV})")
    result.add_argument("--server-url", help=f"Dataset Server base URL (env: {SERVER_ENV})")
    result.add_argument("--catalog-root", help="catalog checkout root (default: repository)")
    result.add_argument("--registry-root", dest="catalog_root", help=argparse.SUPPRESS)
    commands = result.add_subparsers(dest="command", required=True)
    commands.add_parser("init", help="initialize the raw catalog without overwriting files")
    for name in ("fetch", "resolve"):
        command = commands.add_parser(name, help=f"{name} one registered artifact")
        add_entry_format_arguments(command)
    local_import = commands.add_parser(
        "import-local", help="copy a local ROS1 bag into the raw catalog"
    )
    add_entry_format_arguments(local_import)
    local_import.add_argument("--path", required=True)
    publish = commands.add_parser("publish", help="upload and atomically publish through Dataset Server v1")
    add_entry_format_arguments(publish)
    publish.add_argument("--path", required=True)
    publish.add_argument("--metadata", required=True)
    publish.add_argument("--version", default="1")
    sources = commands.add_parser("sources", help="show registered sources and automatic-selection state")
    add_entry_format_arguments(sources)
    resolve_remote = commands.add_parser(
        "resolve-source", help="resolve external share metadata without downloading or writing catalog state"
    )
    add_entry_format_arguments(resolve_remote)
    commands.add_parser("list", aliases=["status"], help="list catalog and local availability")
    return result


def main() -> int:
    args = parser().parse_args()
    try:
        entries = load_catalog(catalog_root(args))
        return {
            "init": command_init,
            "fetch": command_fetch,
            "publish": command_publish,
            "import-local": command_import_local,
            "resolve": command_resolve,
            "sources": command_sources,
            "resolve-source": command_resolve_source,
            "list": command_list,
            "status": command_list,
        }[args.command](args, entries)
    except CatalogError as exc:
        print(json.dumps({"status": "error", "message": str(exc)}, sort_keys=True), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
