"""Tests for GitHub .deb updater helpers."""

from __future__ import annotations

import os
import sys
import unittest
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

os.chdir(ROOT)

from github_deb_updates import (  # noqa: E402
    DebReleaseInfo,
    find_deb_asset,
    is_version_newer,
    release_to_deb_info,
)


class VersionCompareTests(unittest.TestCase):
    def test_newer(self) -> None:
        self.assertTrue(is_version_newer("1.0.2", "1.0.1"))
        self.assertTrue(is_version_newer("v1.1.0", "1.0.9"))
        self.assertFalse(is_version_newer("1.0.1", "1.0.2"))
        self.assertFalse(is_version_newer("1.0.2", "1.0.2"))


class AssetTests(unittest.TestCase):
    def test_find_deb(self) -> None:
        assets: list[dict[str, Any]] = [
            {"name": "notes.txt"},
            {"name": "Telefonbuch-1.0.2-amd64.deb", "browser_download_url": "https://x/y.deb", "size": 10},
        ]
        hit = find_deb_asset(assets)
        assert hit is not None
        self.assertEqual(hit["name"], "Telefonbuch-1.0.2-amd64.deb")

    def test_release_info(self) -> None:
        info = release_to_deb_info(
            {
                "tag_name": "v1.0.2",
                "assets": [
                    {
                        "name": "Telefonbuch-1.0.2-amd64.deb",
                        "browser_download_url": "https://example/x.deb",
                        "size": 42,
                    }
                ],
            }
        )
        self.assertEqual(
            info,
            DebReleaseInfo(
                version="1.0.2",
                deb_url="https://example/x.deb",
                deb_name="Telefonbuch-1.0.2-amd64.deb",
                size=42,
            ),
        )


if __name__ == "__main__":
    unittest.main()
