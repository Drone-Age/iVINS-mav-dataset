#!/usr/bin/env python3
"""Runtime-profile, security and run-manifest unit contracts."""

import tempfile
from pathlib import Path
import unittest

from rosbags.rosbag1 import Writer
from rosbags.typesys import Stores, get_typestore

from dsm_client.profiles import canonical_profile
from dsm_client.runtime import (
    PrepareRunError,
    _convert_rosbag,
    _resource,
    _safe_component,
    _same_origin_download_url,
    _sha256_file,
    _validate_bag,
    load_runtime_profile,
    stable_json,
)
from dsm_client.transport import (
    TransportSecurityError,
    is_loopback_url,
    require_secure_bearer_transport,
)


class RuntimeContractTest(unittest.TestCase):
    def test_dev_4_alias_resolves_to_validated_runtime_profile(self):
        self.assertEqual("dev_04", canonical_profile("dev_4"))
        profile = load_runtime_profile("dev_4")
        self.assertEqual("dev_04", profile["profile"])
        self.assertEqual("/cam0/image_raw", profile["topics"]["camera"])
        self.assertEqual("/imu0", profile["topics"]["imu"])
        self.assertEqual("/vins_estimator/odometry", profile["topics"]["odometry"])

    def test_unvalidated_profile_is_explicitly_unavailable(self):
        with self.assertRaisesRegex(PrepareRunError, "runtime profile unavailable: dev_03"):
            load_runtime_profile("dev_03")

    def test_config_lookup_and_path_traversal(self):
        profile = load_runtime_profile("dev_04")
        config = _resource(profile["implementations"]["vins-neo"]["config"])
        self.assertTrue(config.is_file())
        with self.assertRaisesRegex(PrepareRunError, "invalid dataset ID"):
            _safe_component("../private", "dataset ID")
        with self.assertRaisesRegex(PrepareRunError, "escapes"):
            _resource("../outside")

    def test_json_output_is_stable(self):
        value = {"z": [2, 1], "a": {"value": True}}
        self.assertEqual(stable_json(value), stable_json(value))
        self.assertLess(stable_json(value).find('"a"'), stable_json(value).find('"z"'))

    def test_bearer_token_requires_https_except_loopback(self):
        for url in ("http://127.0.0.1:8080", "http://[::1]:8080", "http://localhost:8080"):
            self.assertTrue(is_loopback_url(url))
            require_secure_bearer_transport(url, "secret")
        require_secure_bearer_transport("https://datasetsmanager.drone-age.org", "secret")
        with self.assertRaisesRegex(TransportSecurityError, "plain HTTP"):
            require_secure_bearer_transport("http://datasetsmanager.drone-age.org", "secret")
        with self.assertRaises(TransportSecurityError):
            require_secure_bearer_transport("https://user@example.org", "secret")
        self.assertEqual(
            "https://datasetsmanager.drone-age.org/v1/artifact",
            _same_origin_download_url(
                "https://datasetsmanager.drone-age.org", "/v1/artifact"
            ),
        )
        with self.assertRaisesRegex(PrepareRunError, "cross-origin"):
            _same_origin_download_url(
                "https://datasetsmanager.drone-age.org",
                "https://attacker.example/artifact",
            )

    def test_pinned_ros1_conversion_records_safe_reusable_rosbag2(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source = root / "source.bag"
            typestore = get_typestore(Stores.ROS1_NOETIC)
            message_type = "std_msgs/msg/String"
            raw = typestore.serialize_ros1(
                typestore.types[message_type](data="fixture"), message_type
            )
            with Writer(source) as writer:
                camera = writer.add_connection(
                    "/cam0/image_raw", message_type, typestore=typestore
                )
                imu = writer.add_connection("/imu0", message_type, typestore=typestore)
                writer.write(camera, 1, raw)
                writer.write(imu, 2, raw)
            source_sha, _ = _sha256_file(source)
            converted, converted_sha, converted_size = _convert_rosbag(
                source, "iv.dev.4.ff.1", source_sha, root / "cache"
            )
            self.assertTrue((converted / "metadata.yaml").is_file())
            self.assertGreater(converted_size, 0)
            _validate_bag(converted, False)
            reused, reused_sha, reused_size = _convert_rosbag(
                source, "iv.dev.4.ff.1", source_sha, root / "cache"
            )
            self.assertEqual((converted, converted_sha, converted_size), (reused, reused_sha, reused_size))


if __name__ == "__main__":
    unittest.main()
