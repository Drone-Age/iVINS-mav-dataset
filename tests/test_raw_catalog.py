"""Offline tests for automatic raw-catalog source selection."""

import importlib.util
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from unittest import mock
from urllib.parse import parse_qs, urlparse

import yaml


REPO = Path(__file__).resolve().parents[1]
SCRIPT = REPO / "scripts" / "raw_catalog.py"
SPEC = importlib.util.spec_from_file_location("raw_catalog", SCRIPT)
RAW_CATALOG = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(RAW_CATALOG)


class FixtureHandler(BaseHTTPRequestHandler):
    payloads = {}
    delays = {}
    html = set()
    fail_download = set()
    requests = []
    graph_ambiguous = False
    graph_file = False
    google_ambiguous = False

    def do_GET(self):
        ranged = self.headers.get("Range") is not None
        self.__class__.requests.append((self.path, ranged))
        parsed = urlparse(self.path)
        if parsed.path == "/drive/v3/files":
            query = parse_qs(parsed.query).get("q", [""])[0]
            if "'folder-id'" in query:
                values = [{"id": "google-ros1", "name": "ROS1", "mimeType": "application/vnd.google-apps.folder"}]
                if self.google_ambiguous:
                    values.append({"id": "google-ros1-copy", "name": "ROS1", "mimeType": "application/vnd.google-apps.folder"})
                self.send_json({"files": values})
                return
            if "'google-ros1'" in query:
                self.send_json({"files": [
                    {"id": "google-bag", "name": "data.bag", "mimeType": "application/octet-stream", "size": str(len(self.payloads["/one.bag"]))},
                    {"id": "google-html", "name": "html.bag", "mimeType": "application/octet-stream", "size": str(len(self.payloads["/html.bag"]))},
                ]})
                return
        if parsed.path in {"/drive/v3/files/google-bag", "/drive/v3/files/google-html"}:
            mapped = "/one.bag" if parsed.path.endswith("google-bag") else "/html.bag"
            payload = self.payloads[mapped]
            if mapped in self.html:
                self.send_response(200)
                self.send_header("Content-Type", "text/html")
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)
                return
            sample = payload[:RAW_CATALOG.PROBE_BYTES] if ranged else payload
            self.send_response(206 if ranged else 200)
            self.send_header("Content-Type", "application/octet-stream")
            self.send_header("Content-Length", str(len(sample)))
            if ranged:
                self.send_header("Content-Range", f"bytes 0-{len(sample) - 1}/{len(payload)}")
            self.end_headers()
            self.wfile.write(sample)
            return
        if self.path.startswith("/v1.0/shares/") and self.path.endswith("/driveItem"):
            if self.graph_file:
                self.send_json({
                    "id": "file", "name": "flight.bag", "size": len(self.payloads["/one.bag"]),
                    "file": {"mimeType": "application/octet-stream"},
                    "@microsoft.graph.downloadUrl": f"http://127.0.0.1:{self.server.server_port}/one.bag",
                })
                return
            self.send_json({"id": "root", "name": "shared", "folder": {}, "parentReference": {"driveId": "drive"}})
            return
        if self.path == "/v1.0/drives/drive/items/root/children":
            values = [{"id": "ros1", "name": "ROS1", "folder": {}}]
            if self.graph_ambiguous:
                values.append({"id": "ros1-duplicate", "name": "ROS1", "folder": {}})
            self.send_json({"value": values})
            return
        if self.path == "/v1.0/drives/drive/items/ros1/children":
            self.send_json({"value": [{
                "id": "bag", "name": "data.bag", "size": len(self.payloads["/one.bag"]),
                "file": {"mimeType": "application/octet-stream"},
                "@microsoft.graph.downloadUrl": f"http://127.0.0.1:{self.server.server_port}/one.bag",
            }]})
            return
        if self.path not in self.payloads:
            self.send_error(404)
            return
        if self.path in self.fail_download and not ranged:
            self.send_error(503)
            return
        time.sleep(self.delays.get(self.path, 0))
        payload = self.payloads[self.path]
        if self.path in self.html:
            self.send_response(200)
            self.send_header("Content-Type", "text/html")
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)
            return
        if ranged:
            sample = payload[:RAW_CATALOG.PROBE_BYTES]
            self.send_response(206)
            self.send_header("Content-Type", "application/octet-stream")
            self.send_header("Content-Length", str(len(sample)))
            self.send_header("Content-Range", f"bytes 0-{len(sample) - 1}/{len(payload)}")
            self.end_headers()
            self.wfile.write(sample)
            return
        self.send_response(200)
        self.send_header("Content-Type", "application/octet-stream")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def send_json(self, value):
        payload = json.dumps(value).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def log_message(self, *_args):
        pass


class RawCatalogTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        FixtureHandler.payloads = {
            "/one.bag": b"one" * 1000,
            "/slow.bag": b"slow" * 1000,
            "/medium.bag": b"medium" * 1000,
            "/fast.bag": b"fast" * 1000,
            "/html.bag": b"<html>not a bag</html>",
            "/fails-full.bag": b"probe works" * 1000,
            **{f"/many-{number}.bag": f"many-{number}".encode() * 1000 for number in range(6)},
        }
        FixtureHandler.delays = {"/slow.bag": 0.12, "/medium.bag": 0.06, "/fast.bag": 0.01, "/one.bag": 0.20}
        FixtureHandler.html = {"/html.bag"}
        FixtureHandler.fail_download = {"/fails-full.bag"}
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), FixtureHandler)
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()
        cls.base_url = f"http://127.0.0.1:{cls.server.server_port}"

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()

    def setUp(self):
        FixtureHandler.requests = []
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.catalog = self.root / "catalog"
        self.raw = self.root / "raw"

    def write_manifest(self, records):
        path = self.catalog / "datasets" / "fixture" / "manifest.yaml"
        path.parent.mkdir(parents=True)
        path.write_text(yaml.safe_dump({"dataset": "fixture", "recordings": records}, sort_keys=False), encoding="utf-8")

    def record(self, standard_id, urls):
        data = {"status": "verified", "url": self.base_url + urls[0]}
        if len(urls) > 1:
            data["mirrors"] = [self.base_url + url for url in urls[1:]]
        return {"id": standard_id, "standard_id": standard_id, "ros_bag": data, "ros_bag2": {"status": "not-published", "url": None}}

    def run_cli(self, *arguments, check=True, env=None):
        command = [sys.executable, str(SCRIPT), "--catalog-root", str(self.catalog), "--raw-root", str(self.raw), *arguments]
        return subprocess.run(command, check=check, capture_output=True, text=True, env=env)

    def write_tiny_ros1_bag(self, path):
        from rosbags.rosbag1 import Writer
        from rosbags.typesys import Stores, get_typestore

        typestore = get_typestore(Stores.ROS1_NOETIC)
        message_type = "std_msgs/msg/String"
        path.parent.mkdir(parents=True, exist_ok=True)
        with Writer(path) as writer:
            connection = writer.add_connection("/fixture", message_type, typestore=typestore)
            message = typestore.types[message_type](data="offline fixture")
            writer.write(connection, 1_000_000_000, typestore.serialize_ros1(message, message_type))

    def seed_local_rosbag(self, record, payload_path):
        self.write_manifest([record])
        destination = RAW_CATALOG.artifact_path(self.raw, record | {"dataset": "fixture", "technical_id": record["id"]}, "rosbag")
        destination.parent.mkdir(parents=True, exist_ok=True)
        self.write_tiny_ros1_bag(destination)
        digest = hashlib.sha256(destination.read_bytes()).hexdigest()
        RAW_CATALOG.atomic_write_json(RAW_CATALOG.index_path(self.raw), {
            "schema_version": 1,
            "artifacts": {
                f"{record['standard_id']}:rosbag": {
                    "standard_id": record["standard_id"],
                    "format": "rosbag",
                    "path": destination.relative_to(self.raw).as_posix(),
                    "sha256": digest,
                    "size_bytes": destination.stat().st_size,
                }
            },
        })
        return destination, digest

    def test_single_source_backward_compatibility(self):
        self.write_manifest([self.record("x.one", ["/one.bag"])])
        result = json.loads(self.run_cli("fetch", "x.one", "--format", "rosbag").stdout)
        self.assertEqual(self.base_url + "/one.bag", result["source_url"])

    def test_direct_rosbag2_download_keeps_existing_database_layout(self):
        record = self.record("x.direct-ros2", ["/one.bag"])
        record["ros_bag2"] = {"status": "verified", "url": self.base_url + "/one.bag"}
        self.write_manifest([record])
        result = json.loads(self.run_cli("fetch", "x.direct-ros2", "--format", "rosbag2").stdout)
        destination = self.raw / result["path"]
        self.assertEqual("data.db3", destination.name)
        self.assertTrue(destination.is_file())
        resolved = json.loads(self.run_cli("resolve", "x.direct-ros2", "--format", "rosbag2").stdout)
        self.assertEqual("available", resolved["local_status"])
        self.assertEqual(FixtureHandler.payloads["/one.bag"], (self.raw / result["path"]).read_bytes())
        self.assertFalse((self.raw / "sources.json").exists())

    def test_all_four_are_probed_in_the_same_bounded_batch(self):
        self.write_manifest([self.record("x.four", ["/slow.bag", "/medium.bag", "/fast.bag", "/one.bag"])])
        result = json.loads(self.run_cli("fetch", "x.four", "--format", "rosbag").stdout)
        ranged = {path for path, is_range in FixtureHandler.requests if is_range}
        self.assertEqual({"/slow.bag", "/medium.bag", "/fast.bag", "/one.bag"}, ranged)
        self.assertIn(
            result["source_url"],
            {self.base_url + path for path in ranged},
        )

    def test_viable_sources_are_ranked_by_measured_throughput(self):
        results = [
            {"url": "slow", "success": True, "seconds": 0.20, "bytes_per_second": 100},
            {"url": "fast", "success": True, "seconds": 0.03, "bytes_per_second": 1000},
            {"url": "medium", "success": True, "seconds": 0.06, "bytes_per_second": 500},
            {"url": "failed", "success": False, "error": "offline"},
        ]
        self.assertEqual(["fast", "medium", "slow"], RAW_CATALOG.ranked_viable(results))

    def test_more_than_four_uses_bounded_first_batch(self):
        paths = [f"/many-{number}.bag" for number in range(6)]
        self.write_manifest([self.record("x.many", paths)])
        self.run_cli("fetch", "x.many", "--format", "rosbag")
        ranged = [path for path, is_range in FixtureHandler.requests if is_range]
        self.assertEqual(4, len(ranged))
        self.assertFalse(any(path in {"/many-4.bag", "/many-5.bag"} for path in ranged))

    def test_cache_prioritization_and_expiry(self):
        self.raw.mkdir()
        urls = [self.base_url + f"/many-{number}.bag" for number in range(6)]
        now = time.time()
        RAW_CATALOG.atomic_write_json(RAW_CATALOG.cache_path(self.raw), {"schema_version": 1, "sources": {
            urls[5]: {"success": True, "seconds": 0.01, "updated_at": now},
            urls[4]: {"success": True, "seconds": 0.02, "updated_at": now - RAW_CATALOG.CACHE_TTL_SECONDS - 1},
        }})
        batches = RAW_CATALOG.candidate_batches(urls, self.raw)
        self.assertEqual(urls[5], batches[0][0])
        self.assertNotIn(urls[4], batches[0])

    def test_three_candidates_reject_invalid_and_html_responses(self):
        self.write_manifest([
            self.record("x.html", ["/html.bag", "/missing.bag", "/one.bag"]),
            self.record("x.fallback", ["/fails-full.bag", "/slow.bag"]),
        ])
        html_result = json.loads(self.run_cli("fetch", "x.html", "--format", "rosbag").stdout)
        self.assertEqual(self.base_url + "/one.bag", html_result["source_url"])
        self.assertEqual(3, len([item for item in FixtureHandler.requests if item[1]]))
        fallback = json.loads(self.run_cli("fetch", "x.fallback", "--format", "rosbag").stdout)
        self.assertEqual(self.base_url + "/slow.bag", fallback["source_url"])
        self.assertIn(("/fails-full.bag", False), FixtureHandler.requests)

    def test_removed_manual_commands_and_read_only_sources(self):
        self.write_manifest([self.record("x.sources", ["/one.bag", "/fast.bag"])])
        state = json.loads(self.run_cli("sources", "x.sources", "--format", "rosbag").stdout)
        self.assertEqual("automatic-fastest", state["selection"])
        removed = self.run_cli("set-source", "x.sources", "--format", "rosbag", "--url", self.base_url + "/fast.bag", check=False)
        self.assertNotEqual(0, removed.returncode)

    def test_catalog_only_is_explicitly_non_downloadable(self):
        record = self.record("x.catalog", ["/one.bag"])
        record["ros_bag"] = {"status": "catalog-only", "url": "https://example.test/catalog"}
        self.write_manifest([record])
        result = self.run_cli("fetch", "x.catalog", "--format", "rosbag", check=False)
        self.assertEqual(2, result.returncode)
        self.assertIn("catalog-only", result.stderr)
        self.assertEqual([], FixtureHandler.requests)
        self.assertFalse(self.raw.exists())

    def test_local_import_copies_preserves_and_hashes_rosbag(self):
        record = self.record("x.import", ["/one.bag"])
        record["ros_bag"] = {
            "status": "local-import",
            "url": "https://example.test/provenance",
        }
        self.write_manifest([record])
        source = self.root / "arbitrary" / "flight.bag"
        source.parent.mkdir()
        payload = b"local ingest fixture"
        source.write_bytes(payload)
        result = json.loads(self.run_cli(
            "import-local", "x.import", "--format", "rosbag", "--path", str(source)
        ).stdout)
        destination = self.raw / result["path"]
        self.assertEqual(payload, source.read_bytes())
        self.assertEqual(payload, destination.read_bytes())
        self.assertEqual("copied", result["import_mode"])
        self.assertEqual(hashlib.sha256(payload).hexdigest(), result["sha256"])
        duplicate = self.run_cli(
            "import-local", "x.import", "--format", "rosbag", "--path", str(source), check=False
        )
        self.assertEqual(2, duplicate.returncode)

    def test_rosbag2_request_falls_back_to_local_rosbag_and_records_provenance(self):
        record = self.record("x.convert", ["/one.bag"])
        source, source_digest = self.seed_local_rosbag(record, self.raw)
        result = json.loads(self.run_cli("fetch", "x.convert", "--format", "rosbag2").stdout)
        destination = self.raw / result["path"]
        self.assertTrue((destination / "metadata.yaml").is_file())
        self.assertTrue(list(destination.glob("*.db3")))
        self.assertEqual("rosbag", result["source_format"])
        self.assertEqual("x.convert", result["source_standard_id"])
        self.assertEqual(source.relative_to(self.raw).as_posix(), result["source_path"])
        self.assertEqual(source_digest, result["source_sha256"])
        self.assertEqual("not-published", result["target_catalog_status"])
        self.assertEqual("rosbags", result["converter"])
        self.assertEqual("sha256-directory-v1", result["hash_kind"])
        resolved = json.loads(self.run_cli("resolve", "x.convert", "--format", "rosbag2").stdout)
        self.assertEqual("available", resolved["local_status"])
        index = json.loads((self.raw / "index.json").read_text(encoding="utf-8"))
        self.assertEqual(result["sha256"], index["artifacts"]["x.convert:rosbag2"]["sha256"])

    def test_rosbag2_conversion_refuses_overwrite_and_preserves_source(self):
        record = self.record("x.no-overwrite", ["/one.bag"])
        source, _ = self.seed_local_rosbag(record, self.raw)
        original = source.read_bytes()
        first = self.run_cli("fetch", "x.no-overwrite", "--format", "rosbag2")
        self.assertEqual(0, first.returncode)
        second = self.run_cli("fetch", "x.no-overwrite", "--format", "rosbag2", check=False)
        self.assertEqual(2, second.returncode)
        self.assertIn("refusing to overwrite", second.stderr)
        self.assertEqual(original, source.read_bytes())

    def test_rosbag2_conversion_failure_is_atomic(self):
        record = self.record("x.atomic", ["/one.bag"])
        source, _ = self.seed_local_rosbag(record, self.raw)
        entry = RAW_CATALOG.load_catalog(self.catalog)["x.atomic"]

        def failed_run(command, **_kwargs):
            staged = Path(command[command.index("--dst") + 1])
            staged.mkdir(parents=True)
            (staged / "partial.db3").write_bytes(b"partial")
            return subprocess.CompletedProcess(command, 9, "", "fixture converter failure")

        with mock.patch.object(RAW_CATALOG, "rosbags_converter", return_value=(["converter"], "test", "safe command")), \
             mock.patch.object(RAW_CATALOG.subprocess, "run", side_effect=failed_run):
            with self.assertRaises(RAW_CATALOG.CatalogError) as failure:
                RAW_CATALOG.convert_rosbag_to_rosbag2(entry, self.raw, source)
        self.assertIn("fixture converter failure", str(failure.exception))
        self.assertFalse(RAW_CATALOG.artifact_path(self.raw, entry, "rosbag2").exists())
        self.assertFalse(list(RAW_CATALOG.artifact_path(self.raw, entry, "rosbag2").parent.glob(".convert.*")))

    def test_missing_converter_has_actionable_error(self):
        with mock.patch.object(RAW_CATALOG, "find_spec", return_value=None):
            with self.assertRaises(RAW_CATALOG.CatalogError) as missing:
                RAW_CATALOG.rosbags_converter()
        self.assertIn("pip install rosbags==0.11.3", str(missing.exception))

    def test_fallback_does_not_fetch_local_import_or_provenance_source(self):
        record = self.record("x.local-only", ["/one.bag"])
        record["ros_bag"] = {
            "status": "local-import",
            "url": "https://example.test/provenance-only",
        }
        self.write_manifest([record])
        result = self.run_cli("fetch", "x.local-only", "--format", "rosbag2", check=False)
        self.assertEqual(2, result.returncode)
        self.assertIn("make the source available first", result.stderr)
        self.assertEqual([], FixtureHandler.requests)

    def test_onedrive_share_encoding(self):
        self.assertEqual(
            "u!aHR0cHM6Ly8xZHJ2Lm1zL2YvYy9leGFtcGxl",
            RAW_CATALOG.onedrive_share_id("https://1drv.ms/f/c/example"),
        )

    def test_onedrive_resolver_success_and_fetch(self):
        share = "https://1drv.ms/f/c/example"
        record = self.record("x.onedrive", ["/one.bag"])
        record["ros_bag"] = {
            "status": "resolvable",
            "url": share,
            "resolver": {"kind": "onedrive-folder", "share_url": share, "selector": "ROS1/data.bag"},
        }
        self.write_manifest([record])
        environment = os.environ.copy()
        environment["DSM_ONEDRIVE_TOKEN"] = "offline-token"
        environment["DSM_ONEDRIVE_API_ROOT"] = self.base_url + "/v1.0"
        metadata = json.loads(self.run_cli(
            "resolve-source", "x.onedrive", "--format", "rosbag", env=environment
        ).stdout)
        self.assertEqual("ROS1/data.bag", metadata["selector"])
        self.assertEqual(len(FixtureHandler.payloads["/one.bag"]), metadata["size_bytes"])
        fetched = json.loads(self.run_cli(
            "fetch", "x.onedrive", "--format", "rosbag", env=environment
        ).stdout)
        self.assertEqual(share, fetched["source_url"])
        self.assertEqual("onedrive-folder", fetched["source_kind"])
        self.assertEqual("ROS1/data.bag", fetched["selected_relative_path"])
        self.assertNotIn("offline-token", fetched["resolved_url"])

    def test_onedrive_missing_and_ambiguous_selectors_are_rejected(self):
        resolver = {"kind": "onedrive-folder", "share_url": "https://1drv.ms/f/c/example", "selector": "Missing/data.bag"}
        with self.assertRaises(RAW_CATALOG.CandidateError) as missing:
            RAW_CATALOG.resolve_onedrive_folder(
                resolver, token="offline-token", api_root=self.base_url + "/v1.0"
            )
        self.assertIn("missing", str(missing.exception))
        FixtureHandler.graph_ambiguous = True
        self.addCleanup(setattr, FixtureHandler, "graph_ambiguous", False)
        resolver["selector"] = "ROS1/data.bag"
        with self.assertRaises(RAW_CATALOG.CandidateError) as ambiguous:
            RAW_CATALOG.resolve_onedrive_folder(
                resolver, token="offline-token", api_root=self.base_url + "/v1.0"
            )
        self.assertIn("ambiguous", str(ambiguous.exception))

    def test_onedrive_file_resolver_success_and_folder_rejection(self):
        resolver = {"kind": "onedrive-file", "share_url": "https://1drv.ms/u/c/example"}
        with self.assertRaises(RAW_CATALOG.CandidateError) as folder:
            RAW_CATALOG.resolve_onedrive_file(
                resolver, token="offline-token", api_root=self.base_url + "/v1.0"
            )
        self.assertIn("does not resolve to a file", str(folder.exception))
        FixtureHandler.graph_file = True
        self.addCleanup(setattr, FixtureHandler, "graph_file", False)
        result = RAW_CATALOG.resolve_onedrive_file(
            resolver, token="offline-token", api_root=self.base_url + "/v1.0"
        )
        self.assertEqual("onedrive-file", result["source_kind"])
        self.assertEqual("flight.bag", result["filename"])
        self.assertEqual(len(FixtureHandler.payloads["/one.bag"]), result["size_bytes"])

    def test_google_drive_folder_id_parsing(self):
        self.assertEqual(
            "folder-id",
            RAW_CATALOG.google_drive_folder_id("https://drive.google.com/drive/folders/folder-id?usp=sharing"),
        )
        self.assertEqual(
            "folder-id",
            RAW_CATALOG.google_drive_folder_id("https://drive.google.com/open?id=folder-id"),
        )
        with self.assertRaises(RAW_CATALOG.CandidateError):
            RAW_CATALOG.google_drive_folder_id("https://example.com/folders/folder-id")

    def test_google_drive_resolver_success_and_absent_credentials(self):
        resolver = {
            "kind": "google-drive-folder",
            "share_url": "https://drive.google.com/drive/folders/folder-id",
            "selector": "ROS1/data.bag",
        }
        with self.assertRaises(RAW_CATALOG.CandidateError) as absent:
            RAW_CATALOG.resolve_google_drive_folder(resolver, api_key="", token="")
        self.assertIn("DSM_GOOGLE_DRIVE_API_KEY", str(absent.exception))
        result = RAW_CATALOG.resolve_google_drive_folder(
            resolver, api_key="offline-key", api_root=self.base_url + "/drive/v3"
        )
        self.assertEqual("google-drive-folder", result["source_kind"])
        self.assertEqual("data.bag", result["filename"])
        self.assertEqual(len(FixtureHandler.payloads["/one.bag"]), result["size_bytes"])
        self.assertIn("alt=media", result["resolved_url"])
        oauth_result = RAW_CATALOG.resolve_google_drive_folder(
            resolver, token="offline-oauth", api_root=self.base_url + "/drive/v3"
        )
        self.assertEqual(
            "Bearer offline-oauth", oauth_result["request_headers"]["Authorization"]
        )
        self.assertNotIn("offline-oauth", oauth_result["resolved_url"])

    def test_google_drive_missing_ambiguous_and_html_are_rejected(self):
        resolver = {
            "kind": "google-drive-folder",
            "share_url": "https://drive.google.com/drive/folders/folder-id",
            "selector": "Missing/data.bag",
        }
        with self.assertRaises(RAW_CATALOG.CandidateError) as missing:
            RAW_CATALOG.resolve_google_drive_folder(
                resolver, api_key="offline-key", api_root=self.base_url + "/drive/v3"
            )
        self.assertIn("missing", str(missing.exception))
        FixtureHandler.google_ambiguous = True
        self.addCleanup(setattr, FixtureHandler, "google_ambiguous", False)
        resolver["selector"] = "ROS1/data.bag"
        with self.assertRaises(RAW_CATALOG.CandidateError) as ambiguous:
            RAW_CATALOG.resolve_google_drive_folder(
                resolver, api_key="offline-key", api_root=self.base_url + "/drive/v3"
            )
        self.assertIn("ambiguous", str(ambiguous.exception))
        FixtureHandler.google_ambiguous = False
        resolver["selector"] = "ROS1/html.bag"
        result = RAW_CATALOG.resolve_google_drive_folder(
            resolver, api_key="offline-key", api_root=self.base_url + "/drive/v3"
        )
        with self.assertRaises(RAW_CATALOG.CandidateError) as html:
            RAW_CATALOG.probe_candidate(result["resolved_url"], result["size_bytes"])
        self.assertIn("HTML", str(html.exception))


if __name__ == "__main__":
    unittest.main()
