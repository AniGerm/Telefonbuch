"""Tests for automatic backup helpers."""

from __future__ import annotations

import os
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

os.chdir(ROOT)

import auto_backup  # noqa: E402


class BackupSettingsTests(unittest.TestCase):
    def test_normalized_clamps(self) -> None:
        s = auto_backup.BackupSettings(
            enabled=True,
            backup_dir="  /tmp/tb-backups  ",
            keep_count=0,
            interval_hours=0.01,
        ).normalized()
        self.assertEqual(s.keep_count, 1)
        self.assertEqual(s.interval_hours, 0.25)
        self.assertEqual(s.backup_dir, "/tmp/tb-backups")


class BackupRetentionTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self._tmp.name)
        self.db = self.dir / "test.db"
        conn = sqlite3.connect(str(self.db))
        conn.execute("CREATE TABLE doctors (id INTEGER PRIMARY KEY)")
        conn.commit()
        conn.close()

        self._old_db = getattr(auto_backup.config, "DATABASE_NAME", None)
        self._old_data = getattr(auto_backup.config, "DATA_DIR", None)
        auto_backup.config.DATABASE_NAME = str(self.db)
        auto_backup.config.DATA_DIR = str(self.dir)

    def tearDown(self) -> None:
        if self._old_db is not None:
            auto_backup.config.DATABASE_NAME = self._old_db
        if self._old_data is not None:
            auto_backup.config.DATA_DIR = self._old_data
        self._tmp.cleanup()

    def test_create_and_cleanup(self) -> None:
        backup_dir = self.dir / "backups"
        auto_backup.save_settings(
            auto_backup.BackupSettings(
                enabled=True,
                backup_dir=str(backup_dir),
                keep_count=2,
                interval_hours=24,
            )
        )
        result = auto_backup.create_backup(prefix="Telefonbuch_Backup", cleanup=False, directory=backup_dir)
        self.assertTrue(Path(result["path"]).is_file())

        # Zusätzliche verwaltete Backups mit unterschiedlichen mtimes
        base = 1_700_000_000
        for i in range(4):
            name = f"Telefonbuch_Backup_2026010{i}_120000.db"
            path = backup_dir / name
            path.write_bytes(b"SQLite format 3\x00")
            os.utime(path, (base + i, base + i))

        removed = auto_backup.cleanup_old_backups(2, backup_dir)
        remaining = auto_backup.list_managed_backups(backup_dir)
        self.assertEqual(len(remaining), 2)
        self.assertGreaterEqual(len(removed), 3)

    def test_name_pattern(self) -> None:
        self.assertTrue(auto_backup.BACKUP_NAME_RE.match("Telefonbuch_Backup_20261217_143000.db"))
        self.assertTrue(auto_backup.BACKUP_NAME_RE.match("Telefonbuch_Auto_20261217_143000.db"))
        self.assertTrue(auto_backup.BACKUP_NAME_RE.match("telefonbuch-pre-update-20261217-143000.db"))
        self.assertFalse(auto_backup.BACKUP_NAME_RE.match("random.db"))

    def test_status_next_due_not_epoch_without_backups(self) -> None:
        backup_dir = self.dir / "empty-backups"
        auto_backup.save_settings(
            auto_backup.BackupSettings(
                enabled=True,
                backup_dir=str(backup_dir),
                keep_count=5,
                interval_hours=24,
            )
        )
        st = auto_backup.status()
        self.assertTrue(st["overdue"])
        self.assertGreater(st["next_due_at"], 1_000_000_000)


if __name__ == "__main__":
    unittest.main()
