"""Canonical family/profile configuration."""

from __future__ import annotations

from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]


def load_aliases() -> dict[str, str]:
    payload = yaml.safe_load((ROOT / "config/profile-aliases.yaml").read_text(encoding="utf-8"))
    return dict(payload["aliases"])


def canonical_profile(value: str | None) -> str:
    profile = (value or "all").strip() or "all"
    return load_aliases().get(profile, profile)


def family_profiles(family: str) -> list[str]:
    payload = yaml.safe_load((ROOT / "config/family-profiles.yaml").read_text(encoding="utf-8"))
    return list(payload["families"].get(family, [payload["default_profile"]]))
