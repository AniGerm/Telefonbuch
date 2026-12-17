"""Tests for git self-update helpers and token-gated API."""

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

import config
from system_update import _parse_tag, get_git_info, verify_update_token


class TagParseTests(unittest.TestCase):
    def test_stable_and_prerelease(self) -> None:
        maj, min_, pat, stable, _ = _parse_tag("v1.2.3")
        self.assertEqual((maj, min_, pat, stable), (1, 2, 3, 1))
        *_, is_stable, _ = _parse_tag("v1.2.3-rc1")
        self.assertEqual(is_stable, 0)


class TokenTests(unittest.TestCase):
    def test_token_required(self) -> None:
        previous = config.UPDATE_TOKEN
        try:
            config.UPDATE_TOKEN = ""
            self.assertFalse(verify_update_token("anything"))
            config.UPDATE_TOKEN = "secret"
            self.assertFalse(verify_update_token(""))
            self.assertFalse(verify_update_token("wrong"))
            self.assertTrue(verify_update_token("secret"))
        finally:
            config.UPDATE_TOKEN = previous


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
                # HEAD..tag has 0 commits when HEAD already contains the tag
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


class ApiTokenGateTests(unittest.TestCase):
    def test_apply_requires_token(self) -> None:
        previous = config.UPDATE_TOKEN
        config.UPDATE_TOKEN = "test-token"
        try:
            from app import app

            client = app.test_client()
            res = client.post("/api/system/update/apply", json={"channel": "stable"})
            self.assertEqual(res.status_code, 401)
            res_ok_auth_fail_git = client.post(
                "/api/system/update/apply",
                json={"channel": "stable", "token": "test-token"},
                headers={"X-Update-Token": "test-token"},
            )
            # Token OK; may 500 if no remote / dirty — must not be 401
            self.assertNotEqual(res_ok_auth_fail_git.status_code, 401)
        finally:
            config.UPDATE_TOKEN = previous


if __name__ == "__main__":
    unittest.main()
