"""Cross-repository Dataset Server v1 end-to-end demonstration."""

import hashlib
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
import unittest

from werkzeug.serving import make_server

REPO = Path(__file__).resolve().parents[1]
SERVER_REPO_VALUE = os.environ.get("DSM_SERVER_REPO")
SERVER_REPO = Path(SERVER_REPO_VALUE).resolve() if SERVER_REPO_VALUE else None
SERVER = None
if SERVER_REPO is not None:
    sys.path.insert(0, str(SERVER_REPO))
    SERVER_SPEC = importlib.util.spec_from_file_location("dataset_server_v1", SERVER_REPO / "server.py")
    SERVER = importlib.util.module_from_spec(SERVER_SPEC)
    SERVER_SPEC.loader.exec_module(SERVER)


class V1IntegrationTest(unittest.TestCase):
    @unittest.skipUnless(SERVER is not None, "set DSM_SERVER_REPO for cross-repository integration")
    def test_publish_snapshot_import_fetch_byte_identical(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            os.environ["DSM_DATA_ROOT"] = str(root / "server")
            os.environ["DSM_DATABASE"] = str(root / "server" / "catalog.sqlite3")
            _, integration_key = SERVER.api_keys.create_api_key("integration", "admin")
            httpd = make_server("127.0.0.1", 0, SERVER.app, threaded=True)
            thread = threading.Thread(target=httpd.serve_forever, daemon=True)
            thread.start()
            base = f"http://127.0.0.1:{httpd.server_port}"
            artifact = REPO / "tests" / "fixtures" / "artifact.bin"
            metadata = REPO / "tests" / "fixtures" / "public-metadata.json"
            env = {**os.environ, "DSM_SERVER_URL": base}
            command = [
                sys.executable, str(REPO / "scripts" / "raw_catalog.py"),
                "--catalog-root", str(REPO), "--raw-root", str(root / "client"),
                "publish", "iv.dev.4.ff.1", "--format", "rosbag", "--version", "1",
                "--path", str(artifact), "--metadata", str(metadata),
            ]
            try:
                denied = subprocess.run(command, capture_output=True, text=True, env=env)
                self.assertEqual(2, denied.returncode)
                self.assertNotIn(integration_key, denied.stdout + denied.stderr)
                env["DSM_SERVER_TOKEN"] = integration_key
                published = subprocess.run(command, check=True, capture_output=True, text=True, env=env)
                self.assertEqual("published", json.loads(published.stdout)["state"])

                snapshot = SERVER.app.test_client().get(
                    "/v1/catalog",
                    headers={"Authorization": f"Bearer {integration_key}"},
                ).json
                admin_spec = importlib.util.spec_from_file_location(
                    "catalog_admin", REPO / "scripts" / "catalog_admin.py"
                )
                admin = importlib.util.module_from_spec(admin_spec)
                admin_spec.loader.exec_module(admin)
                rendered_once = admin.render(snapshot)
                rendered_twice = admin.render(snapshot)
                self.assertEqual(rendered_once, rendered_twice)
                admin.validate(snapshot)
                catalog = root / "catalog"
                catalog.mkdir()
                (catalog / "catalog.json").write_text(
                    json.dumps(snapshot), encoding="utf-8"
                )

                fetched = subprocess.run([
                    sys.executable, str(REPO / "scripts" / "raw_catalog.py"),
                    "--catalog-root", str(catalog), "--raw-root", str(root / "client"),
                    "--server-url", base, "fetch", "iv.dev.4.ff.1", "--format", "rosbag",
                ], check=True, capture_output=True, text=True, env=env)
                destination = root / "client" / json.loads(fetched.stdout)["path"]
                self.assertEqual(artifact.read_bytes(), destination.read_bytes())
                self.assertEqual(
                    hashlib.sha256(artifact.read_bytes()).hexdigest(),
                    json.loads(fetched.stdout)["sha256"],
                )
            finally:
                httpd.shutdown()
                thread.join(timeout=5)
                os.environ.pop("DSM_DATA_ROOT", None)
                os.environ.pop("DSM_DATABASE", None)


if __name__ == "__main__":
    unittest.main()
