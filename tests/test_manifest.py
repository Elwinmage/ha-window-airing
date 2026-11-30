"""The manifest, as hassfest wants it: checked here so a commit fails before CI does."""
from __future__ import annotations

import json
from pathlib import Path

from custom_components.window_airing.const import DOMAIN

MANIFEST = Path(__file__).parent.parent / "custom_components" / DOMAIN / "manifest.json"


def _hassfest_order(key: str) -> str:
    """`domain` and `name` first, then alphabetical order."""
    return {"domain": ".domain", "name": ".name"}.get(key, key)


def test_manifest_keys_are_sorted() -> None:
    keys = list(json.loads(MANIFEST.read_text()))

    assert keys == sorted(keys, key=_hassfest_order)


def test_manifest_describes_this_integration() -> None:
    manifest = json.loads(MANIFEST.read_text())

    assert manifest["domain"] == DOMAIN
    assert manifest["config_flow"] is True
    # Required for a custom integration, and set by the release workflow.
    assert manifest["version"]
    for key in ("documentation", "issue_tracker"):
        assert manifest[key].startswith("https://")
