#!/usr/bin/env python3
"""JSON Schema validation for Client manifests."""

import json
import unittest
from pathlib import Path

import jsonschema
import yaml

ROOT = Path(__file__).resolve().parents[1]


class ManifestTest(unittest.TestCase):
    def validate(self, schema_name: str, instance: Path):
        schema = json.loads((ROOT / "schemas" / schema_name).read_text(encoding="utf-8"))
        jsonschema.Draft202012Validator.check_schema(schema)
        jsonschema.validate(yaml.safe_load(instance.read_text(encoding="utf-8")), schema)

    def test_repository_manifest(self):
        self.validate("repository-manifest.schema.json", ROOT / "manifest/repository.yaml")

    def test_profile_manifests(self):
        self.validate("profile-aliases.schema.json", ROOT / "config/profile-aliases.yaml")
        self.validate("family-profiles.schema.json", ROOT / "config/family-profiles.yaml")

    def test_dataset_manifests(self):
        schema = json.loads((ROOT / "schemas/dataset-manifest.schema.json").read_text(encoding="utf-8"))
        for manifest in sorted((ROOT / "datasets").glob("**/manifest.yaml")):
            with self.subTest(manifest=str(manifest.relative_to(ROOT))):
                jsonschema.validate(yaml.safe_load(manifest.read_text(encoding="utf-8")), schema)

    def test_runtime_profiles_and_suites(self):
        runtime_schema = json.loads(
            (ROOT / "schemas/runtime-profile.schema.json").read_text(encoding="utf-8")
        )
        suite_schema = json.loads(
            (ROOT / "schemas/test-suite.schema.json").read_text(encoding="utf-8")
        )
        for profile in sorted((ROOT / "runtime-profiles").glob("*.yaml")):
            jsonschema.validate(yaml.safe_load(profile.read_text(encoding="utf-8")), runtime_schema)
        for suite in sorted((ROOT / "test-suites").glob("*.yaml")):
            jsonschema.validate(yaml.safe_load(suite.read_text(encoding="utf-8")), suite_schema)

    def test_contract_fixtures(self):
        fixtures = {
            "dataset-manifest.schema.json": "dataset-manifest.valid.json",
            "family-profiles.schema.json": "family-profiles.valid.json",
            "profile-aliases.schema.json": "profile-aliases.valid.json",
        }
        for schema_name, fixture_name in fixtures.items():
            with self.subTest(schema=schema_name):
                self.validate(schema_name, ROOT / "fixtures" / fixture_name)


if __name__ == "__main__":
    unittest.main()
