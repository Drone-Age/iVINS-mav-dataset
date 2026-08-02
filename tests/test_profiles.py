#!/usr/bin/env python3
"""Profile normalization tests."""

import unittest

from dsm_client.profiles import canonical_profile, family_profiles


class ProfileTest(unittest.TestCase):
    def test_aliases(self):
        expected = {
            None: "all",
            "general": "all",
            "dev_0": "dev_01",
            "dev_2": "dev_02",
            "dev_3": "dev_03",
            "dev_4": "dev_04",
            "dev4": "dev_04",
        }
        self.assertEqual(expected, {value: canonical_profile(value) for value in expected})

    def test_profiles_are_family_scoped(self):
        self.assertEqual(["all"], family_profiles("euroc"))
        self.assertIn("dev_04", family_profiles("ivins"))
        self.assertEqual(["all"], family_profiles("unknown"))


if __name__ == "__main__":
    unittest.main()
