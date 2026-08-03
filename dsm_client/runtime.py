"""Prepare immutable dataset runs for VINS implementations."""

from __future__ import annotations

from dataclasses import dataclass
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import sysconfig
import tempfile
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import urljoin, urlsplit
from urllib.request import Request, urlopen
import zipfile

import yaml

from . import __version__
from .profiles import canonical_profile
from .transport import TransportSecurityError, require_secure_bearer_transport


ROOT = Path(__file__).resolve().parents[1]
INSTALLED_RESOURCE_ROOT = Path(sysconfig.get_path("data")) / "share" / "datasetsmanager-client"
RESOURCE_ROOT = ROOT if (ROOT / "runtime-profiles").is_dir() else INSTALLED_RESOURCE_ROOT
ROSBAGS_VERSION = "0.11.3"
SAFE_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")
SHA256 = re.compile(r"^[0-9a-f]{64}$")


class PrepareRunError(RuntimeError):
    """A run manifest could not be prepared safely."""


@dataclass(frozen=True)
class PreparedArtifact:
    path: Path
    version: str
    sha256: str
    size: int
    source_format: str
    source_sha256: str
    converted: bool = False
    converter_version: str | None = None


def _safe_component(value: object, label: str) -> str:
    result = str(value)
    if not SAFE_ID.fullmatch(result) or result in {".", ".."}:
        raise PrepareRunError(f"invalid {label}: {result!r}")
    return result


def _sha256_file(path: Path) -> tuple[str, int]:
    digest = hashlib.sha256()
    size = 0
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
            size += len(chunk)
    return digest.hexdigest(), size


def _sha256_directory(path: Path) -> tuple[str, int]:
    digest = hashlib.sha256()
    size = 0
    files = sorted(item for item in path.rglob("*") if item.is_file())
    if not files:
        raise PrepareRunError(f"artifact directory contains no files: {path}")
    for item in files:
        relative = item.relative_to(path).as_posix().encode("utf-8")
        digest.update(len(relative).to_bytes(4, "big"))
        digest.update(relative)
        with item.open("rb") as stream:
            for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                digest.update(chunk)
                size += len(chunk)
    return digest.hexdigest(), size


def _atomic_json(path: Path, value: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    descriptor, temporary_name = tempfile.mkstemp(
        prefix=f".{path.name}.", suffix=".tmp", dir=path.parent
    )
    temporary = Path(temporary_name)
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8", newline="\n") as stream:
            json.dump(value, stream, indent=2, sort_keys=True, ensure_ascii=False)
            stream.write("\n")
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


def _request(url: str, token: str, accept: str) -> tuple[bytes, dict[str, str]]:
    try:
        require_secure_bearer_transport(url, token)
    except TransportSecurityError as exc:
        raise PrepareRunError(str(exc)) from exc
    request = Request(
        url,
        headers={"Accept": accept, "Authorization": f"Bearer {token}"},
    )
    try:
        with urlopen(request, timeout=60) as response:
            return response.read(), dict(response.headers.items())
    except HTTPError as exc:
        detail = ""
        try:
            detail = json.loads(exc.read()).get("error", {}).get("message", "")
        except (json.JSONDecodeError, AttributeError):
            pass
        raise PrepareRunError(
            f"Dataset Server request failed ({exc.code})"
            + (f": {detail}" if detail else "")
        ) from exc
    except (URLError, TimeoutError, OSError) as exc:
        raise PrepareRunError(f"Dataset Server is unreachable: {exc}") from exc


def _catalog(server_url: str, token: str) -> dict[str, Any]:
    body, _ = _request(server_url.rstrip("/") + "/v1/catalog", token, "application/json")
    try:
        value = json.loads(body)
    except json.JSONDecodeError as exc:
        raise PrepareRunError("Dataset Server returned invalid catalog JSON") from exc
    if value.get("schema_version") != "1.0" or not isinstance(value.get("datasets"), list):
        raise PrepareRunError("unsupported Dataset Server catalog schema")
    return value


def _same_origin_download_url(server_url: str, download_url: str) -> str:
    candidate = urljoin(server_url.rstrip("/") + "/", download_url)

    def origin(url: str) -> tuple[str, str, int]:
        parsed = urlsplit(url)
        if parsed.scheme not in {"http", "https"} or not parsed.hostname:
            raise PrepareRunError("artifact download URL must be absolute HTTP(S)")
        try:
            port = parsed.port or (443 if parsed.scheme == "https" else 80)
        except ValueError as exc:
            raise PrepareRunError("artifact download URL has an invalid port") from exc
        return parsed.scheme.lower(), parsed.hostname.rstrip(".").lower(), port

    if origin(candidate) != origin(server_url):
        raise PrepareRunError("refusing to send DSM_SERVER_TOKEN to a cross-origin artifact URL")
    return candidate


def _resource(relative: str) -> Path:
    candidate = (RESOURCE_ROOT / relative).resolve()
    root = RESOURCE_ROOT.resolve()
    try:
        candidate.relative_to(root)
    except ValueError as exc:
        raise PrepareRunError("runtime resource path escapes the Client installation") from exc
    if not candidate.is_file():
        raise PrepareRunError(f"runtime resource is missing: {relative}")
    return candidate


def load_runtime_profile(profile: str) -> dict[str, Any]:
    canonical = canonical_profile(profile)
    if canonical != "dev_04":
        raise PrepareRunError(f"runtime profile unavailable: {canonical}")
    path = _resource(f"runtime-profiles/{_safe_component(canonical, 'profile')}.yaml")
    value = yaml.safe_load(path.read_text(encoding="utf-8"))
    if value.get("schema_version") != "1.0" or value.get("profile") != canonical:
        raise PrepareRunError(f"invalid runtime profile: {canonical}")
    return value


def _suite(name: str) -> dict[str, Any]:
    path = _resource(f"test-suites/{_safe_component(name, 'suite')}.yaml")
    value = yaml.safe_load(path.read_text(encoding="utf-8"))
    if value.get("schema_version") != "1.0" or value.get("name") != name:
        raise PrepareRunError(f"invalid test suite: {name}")
    return value


def _validate_bag(path: Path, allow_test_fixture: bool) -> None:
    if allow_test_fixture:
        return
    if path.is_file() and path.stat().st_size <= 64:
        raise PrepareRunError("fixture-sized artifact is forbidden for a real dataset run")
    try:
        from rosbags.highlevel import AnyReader
    except ImportError as exc:
        raise PrepareRunError(
            f"bag validation requires the pinned converter dependency rosbags=={ROSBAGS_VERSION}"
        ) from exc
    try:
        with AnyReader([path]) as reader:
            if not reader.connections:
                raise PrepareRunError("bag contains no topics")
    except PrepareRunError:
        raise
    except Exception as exc:
        raise PrepareRunError(f"artifact does not pass rosbag validation: {exc}") from exc


def _download_artifact(
    server_url: str,
    token: str,
    dataset_id: str,
    artifact: dict[str, Any],
    cache_dir: Path,
) -> Path:
    version = _safe_component(artifact.get("version"), "artifact version")
    source_format = _safe_component(artifact.get("format"), "artifact format")
    expected_sha = str(artifact.get("sha256", ""))
    expected_size = artifact.get("size")
    if not SHA256.fullmatch(expected_sha) or not isinstance(expected_size, int) or expected_size < 0:
        raise PrepareRunError("artifact has invalid immutable metadata")
    suffix = ".bag" if source_format == "rosbag" else ".zip"
    destination = (
        cache_dir / "artifacts" / dataset_id / source_format / version / expected_sha / f"artifact{suffix}"
    )
    if destination.exists():
        actual_sha, actual_size = _sha256_file(destination)
        if actual_sha != expected_sha or actual_size != expected_size:
            raise PrepareRunError("checksum mismatch in cached artifact; refusing unsafe reuse")
        return destination

    destination.parent.mkdir(parents=True, exist_ok=True)
    relative_url = str(artifact.get("download_url", ""))
    url = _same_origin_download_url(server_url, relative_url)
    descriptor, temporary_name = tempfile.mkstemp(prefix=".download.", dir=destination.parent)
    temporary = Path(temporary_name)
    try:
        try:
            require_secure_bearer_transport(url, token)
        except TransportSecurityError as exc:
            raise PrepareRunError(str(exc)) from exc
        request = Request(
            url,
            headers={
                "Accept": "application/octet-stream",
                "Authorization": f"Bearer {token}",
            },
        )
        digest = hashlib.sha256()
        count = 0
        output = os.fdopen(descriptor, "wb")
        descriptor = -1
        try:
            with output, urlopen(request, timeout=60) as response:
                while True:
                    chunk = response.read(1024 * 1024)
                    if not chunk:
                        break
                    output.write(chunk)
                    digest.update(chunk)
                    count += len(chunk)
                output.flush()
                os.fsync(output.fileno())
        except HTTPError as exc:
            raise PrepareRunError(f"Dataset Server artifact request failed ({exc.code})") from exc
        except (URLError, TimeoutError, OSError) as exc:
            raise PrepareRunError(f"Dataset Server artifact download failed: {exc}") from exc
        actual_sha, actual_size = digest.hexdigest(), count
        if actual_sha != expected_sha or actual_size != expected_size:
            raise PrepareRunError("Dataset Server artifact size/SHA-256 verification failed")
        try:
            os.link(temporary, destination)
        except FileExistsError:
            actual_sha, actual_size = _sha256_file(destination)
            if actual_sha != expected_sha or actual_size != expected_size:
                raise PrepareRunError("checksum mismatch in concurrent cache entry")
        temporary.unlink(missing_ok=True)
        return destination
    finally:
        try:
            if descriptor >= 0:
                os.close(descriptor)
        except OSError:
            pass
        temporary.unlink(missing_ok=True)


def _conversion_version() -> str:
    try:
        from importlib.metadata import version

        actual = version("rosbags")
    except Exception as exc:
        raise PrepareRunError(f"ROS1 conversion requires rosbags=={ROSBAGS_VERSION}") from exc
    if actual != ROSBAGS_VERSION:
        raise PrepareRunError(
            f"ROS1 conversion requires rosbags=={ROSBAGS_VERSION}, found {actual}"
        )
    return actual


def _convert_rosbag(source: Path, dataset_id: str, source_sha: str, cache_dir: Path) -> tuple[Path, str, int]:
    converter_version = _conversion_version()
    root = cache_dir / "converted" / dataset_id / "rosbag2" / source_sha / f"rosbags-{converter_version}"
    destination = root / "data"
    record_path = root / "conversion.json"
    if destination.exists() or record_path.exists():
        if not destination.is_dir() or not record_path.is_file():
            raise PrepareRunError("incomplete converted artifact cache entry")
        record = json.loads(record_path.read_text(encoding="utf-8"))
        actual_sha, actual_size = _sha256_directory(destination)
        if (
            record.get("source_sha256") != source_sha
            or record.get("converted_sha256") != actual_sha
            or record.get("converter_version") != converter_version
        ):
            raise PrepareRunError("checksum mismatch in converted artifact cache")
        return destination, actual_sha, actual_size

    root.mkdir(parents=True, exist_ok=True)
    temporary_root = Path(tempfile.mkdtemp(prefix=".convert.", dir=root))
    staged = temporary_root / "data"
    command = [
        sys.executable,
        "-m",
        "rosbags.convert",
        "--src",
        str(source),
        "--dst",
        str(staged),
        "--dst-storage",
        "sqlite3",
    ]
    try:
        completed = subprocess.run(command, capture_output=True, text=True, check=False)
        if completed.returncode:
            detail = (completed.stderr or completed.stdout or "no diagnostic output").strip()
            raise PrepareRunError(f"rosbags conversion failed: {detail}")
        if not (staged / "metadata.yaml").is_file() or not list(staged.glob("*.db3")):
            raise PrepareRunError("rosbags conversion did not produce a valid rosbag2 directory")
        converted_sha, converted_size = _sha256_directory(staged)
        try:
            os.rename(staged, destination)
        except FileExistsError as exc:
            raise PrepareRunError("converted artifact appeared concurrently") from exc
        _atomic_json(
            record_path,
            {
                "converter": "rosbags",
                "converter_version": converter_version,
                "converted_sha256": converted_sha,
                "source_sha256": source_sha,
            },
        )
        return destination, converted_sha, converted_size
    finally:
        shutil.rmtree(temporary_root, ignore_errors=True)


def _extract_rosbag2(archive: Path, dataset_id: str, sha256: str, cache_dir: Path) -> tuple[Path, str, int]:
    root = cache_dir / "extracted" / dataset_id / "rosbag2" / sha256
    destination = root / "data"
    record_path = root / "extraction.json"
    if destination.exists() or record_path.exists():
        if not destination.is_dir() or not record_path.is_file():
            raise PrepareRunError("incomplete rosbag2 extraction cache entry")
        record = json.loads(record_path.read_text(encoding="utf-8"))
        actual_sha, actual_size = _sha256_directory(destination)
        if record.get("archive_sha256") != sha256 or record.get("content_sha256") != actual_sha:
            raise PrepareRunError("checksum mismatch in extracted rosbag2 cache")
        return destination, actual_sha, actual_size
    root.mkdir(parents=True, exist_ok=True)
    temporary_root = Path(tempfile.mkdtemp(prefix=".extract.", dir=root))
    staged = temporary_root / "data"
    staged.mkdir()
    try:
        with zipfile.ZipFile(archive) as source:
            for member in source.infolist():
                target = (staged / member.filename).resolve()
                try:
                    target.relative_to(staged.resolve())
                except ValueError as exc:
                    raise PrepareRunError("unsafe path in rosbag2 archive") from exc
            source.extractall(staged)
        content_sha, content_size = _sha256_directory(staged)
        os.rename(staged, destination)
        _atomic_json(
            record_path,
            {"archive_sha256": sha256, "content_sha256": content_sha},
        )
        return destination, content_sha, content_size
    except (zipfile.BadZipFile, OSError) as exc:
        raise PrepareRunError(f"invalid rosbag2 archive: {exc}") from exc
    finally:
        shutil.rmtree(temporary_root, ignore_errors=True)


def _prepare_artifact(
    server_url: str,
    token: str,
    dataset: dict[str, Any],
    requested_format: str,
    cache_dir: Path,
    allow_test_fixture: bool,
) -> PreparedArtifact:
    artifacts = [item for item in dataset.get("artifacts", []) if item.get("state") == "published"]
    direct = [item for item in artifacts if item.get("format") == requested_format]
    if direct:
        selected = sorted(direct, key=lambda item: str(item.get("version")))[-1]
        archive = _download_artifact(server_url, token, dataset["id"], selected, cache_dir)
        if requested_format == "rosbag2":
            path, content_sha, content_size = _extract_rosbag2(
                archive, dataset["id"], selected["sha256"], cache_dir
            )
            _validate_bag(path, allow_test_fixture)
            return PreparedArtifact(
                path, str(selected["version"]), content_sha, content_size,
                "rosbag2", str(selected["sha256"]), False, None,
            )
        _validate_bag(archive, allow_test_fixture)
        return PreparedArtifact(
            archive, str(selected["version"]), str(selected["sha256"]),
            int(selected["size"]), requested_format, str(selected["sha256"]), False, None,
        )
    if requested_format != "rosbag2" or "rosbag2" not in dataset.get("derivable_formats", []):
        raise PrepareRunError(f"{dataset['id']} {requested_format} is neither published nor derivable")
    sources = [item for item in artifacts if item.get("format") == "rosbag"]
    if not sources:
        raise PrepareRunError(f"{dataset['id']} has no published ROS1 source artifact")
    source_meta = sorted(sources, key=lambda item: str(item.get("version")))[-1]
    source = _download_artifact(server_url, token, dataset["id"], source_meta, cache_dir)
    _validate_bag(source, allow_test_fixture)
    if allow_test_fixture:
        return PreparedArtifact(
            source, str(source_meta["version"]), str(source_meta["sha256"]),
            int(source_meta["size"]), "rosbag", str(source_meta["sha256"]), False, None,
        )
    path, converted_sha, converted_size = _convert_rosbag(
        source, dataset["id"], source_meta["sha256"], cache_dir
    )
    _validate_bag(path, False)
    return PreparedArtifact(
        path, str(source_meta["version"]), converted_sha, converted_size,
        "rosbag", str(source_meta["sha256"]), True, ROSBAGS_VERSION,
    )


def prepare_run(
    dataset_id: str,
    implementation: str,
    suite_name: str,
    requested_format: str,
    server_url: str,
    token: str,
    cache_dir: Path,
    asserted_profile: str | None = None,
    allow_test_fixture: bool = False,
) -> dict[str, Any]:
    dataset_id = _safe_component(dataset_id, "dataset ID")
    implementation = _safe_component(implementation, "implementation")
    if requested_format not in {"rosbag", "rosbag2"}:
        raise PrepareRunError(f"unsupported artifact format: {requested_format}")
    if not token:
        raise PrepareRunError("DSM_SERVER_TOKEN is required")
    catalog = _catalog(server_url, token)
    matches = [item for item in catalog["datasets"] if item.get("id") == dataset_id]
    if len(matches) != 1:
        raise PrepareRunError(f"dataset not found in Dataset Server catalog: {dataset_id}")
    dataset = matches[0]
    profile_name = canonical_profile(dataset.get("profile"))
    if asserted_profile and canonical_profile(asserted_profile) != profile_name:
        raise PrepareRunError(
            f"dataset/profile mismatch: manifest={profile_name}, assertion={canonical_profile(asserted_profile)}"
        )
    profile = load_runtime_profile(profile_name)
    compatible = profile.get("compatible_dataset_ids", [])
    if dataset_id not in compatible:
        raise PrepareRunError(f"dataset {dataset_id} is incompatible with runtime profile {profile_name}")
    implementation_profile = profile.get("implementations", {}).get(implementation)
    if not implementation_profile:
        raise PrepareRunError(
            f"implementation {implementation} is unavailable for runtime profile {profile_name}"
        )
    suite = _suite(suite_name)
    cases = [
        item for item in suite.get("cases", [])
        if item.get("dataset_id") == dataset_id and item.get("implementation") == implementation
    ]
    if len(cases) != 1:
        raise PrepareRunError(
            f"suite {suite_name} has no unique case for {dataset_id} + {implementation}"
        )
    config_path = _resource(str(implementation_profile["config"]))
    config_sha, _ = _sha256_file(config_path)
    artifact = _prepare_artifact(
        server_url, token, dataset, requested_format, cache_dir.resolve(), allow_test_fixture
    )
    launch_arguments = dict(implementation_profile.get("launch_arguments", {}))
    launch_arguments.update(
        {"config_file": str(config_path), "vins_folder": str(config_path.parent) + os.sep}
    )
    return {
        "acceptance": dict(cases[0]["acceptance"]),
        "artifact": {
            "converted": artifact.converted,
            "converter": (
                {"name": "rosbags", "version": artifact.converter_version}
                if artifact.converted else None
            ),
            "format": requested_format if artifact.converted else (
                requested_format if artifact.source_format == requested_format else artifact.source_format
            ),
            "path": str(artifact.path.resolve()),
            "sha256": artifact.sha256,
            "size": artifact.size,
            "source_format": artifact.source_format,
            "source_sha256": artifact.source_sha256,
            "version": artifact.version,
        },
        "client": {"name": "datasetsmanager-client", "version": __version__},
        "config": {
            "path": str(config_path),
            "relative_path": str(implementation_profile["config"]),
            "sha256": config_sha,
        },
        "dataset": {"id": dataset_id, "profile": profile_name},
        "implementation": implementation,
        "launch": {
            "arguments": launch_arguments,
            "file": str(implementation_profile["launch_file"]),
            "package": str(implementation_profile["launch_package"]),
        },
        "schema_version": "1.0",
        "suite": {"name": suite_name, "version": str(suite["version"])},
        "topics": dict(profile["topics"]),
    }


def stable_json(value: dict[str, Any]) -> str:
    return json.dumps(value, indent=2, sort_keys=True, ensure_ascii=False) + "\n"
