"""Tests for git self-update helpers and open update API."""

from __future__ import annotations

import os
import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

os.chdir(ROOT)

from system_update import _parse_tag, get_git_info


class TagParseTests(unittest.TestCase):
    def test_stable_and_prerelease(self) -> None:
        maj, min_, pat, stable, _ = _parse_tag("v1.2.3")
        self.assertEqual((maj, min_, pat, stable), (1, 2, 3, 1))
        *_, is_stable, _ = _parse_tag("v1.2.3-rc1")
        self.assertEqual(is_stable, 0)


class GitInfoTests(unittest.TestCase):
    def test_not_a_repo_shape(self) -> None:
        with mock.patch("system_update._run_git_cmd", return_value=(1, "", "fail")):
            info = get_git_info(fetch_remote=False)
        self.assertFalse(info["is_git_repo"])
        self.assertFalse(info["update_available"])

    def test_no_downgrade_when_head_ahead_of_tag(self) -> None:
        """HEAD newer than latest tag → update_available False."""

        def fake_git(args, timeout=20):  # noqa: ANN001, ARG001
            cmd = " ".join(args)
            if args[:2] == ["rev-parse", "--is-inside-work-tree"]:
                return 0, "true", ""
            if args[:2] == ["rev-parse", "--abbrev-ref"]:
                return 0, "main", ""
            if args == ["rev-parse", "HEAD"]:
                return 0, "bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb", ""
            if args[:2] == ["rev-parse", "--short"]:
                return 0, "bbbbbbb", ""
            if "format=%cd" in cmd:
                return 0, "2026-01-01", ""
            if "format=%s" in cmd:
                return 0, "msg", ""
            if args[:2] == ["describe", "--tags"] and "--exact-match" in args:
                return 1, "", ""
            if args[:2] == ["describe", "--tags"]:
                return 0, "v1.0.0-1-gbbbbbbb", ""
            if args[:2] == ["status", "--porcelain"]:
                return 0, "", ""
            if "remote.origin.url" in cmd:
                return 0, "https://github.com/AniGerm/Telefonbuch.git", ""
            if args[:2] == ["tag", "-l"] and any(a.startswith("--sort") for a in args):
                return 0, "v1.0.0", ""
            if args[:2] == ["tag", "-l"] and any(a.startswith("--format") for a in args):
                return 0, "release notes", ""
            if args[:3] == ["rev-list", "-n", "1"]:
                return 0, "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa", ""
            if args[:3] == ["rev-list", "--count"]:
                return 0, "0", ""
            if args[0] == "fetch":
                return 0, "", ""
            if args[0] == "log":
                return 0, "", ""
            return 0, "", ""

        with mock.patch("system_update._run_git_cmd", side_effect=fake_git):
            info = get_git_info(channel="stable", fetch_remote=True)
        self.assertTrue(info["is_git_repo"])
        self.assertFalse(info["update_available"])
        self.assertEqual(info["target"]["tag"], "v1.0.0")


class ApiUpdateNoTokenTests(unittest.TestCase):
    def test_apply_does_not_require_token(self) -> None:
        from app import app

        client = app.test_client()
        with mock.patch("app.deb_updates.check_for_update", return_value={"available": False, "error": "kein update"}):
            res = client.post("/api/system/update/apply", json={"channel": "stable"})
        # Ohne Token: kein 401 — ggf. 400 weil kein Update
        self.assertNotEqual(res.status_code, 401)
        self.assertEqual(res.status_code, 400)


if __name__ == "__main__":
    unittest.main()
