"""Automatische Datenbank-Backups mit Retention und einstellbarem Verzeichnis."""

from __future__ import annotations

import json
import logging
import os
import re
import sqlite3
import threading
import time
from dataclasses import asdict, dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

import config

logger = logging.getLogger(__name__)

BACKUP_NAME_RE = re.compile(r"^(Telefonbuch_(?:Backup|Auto)_\d{8}_\d{6}|telefonbuch-pre-update-\d{8}-\d{6})\.db$")

_lock = threading.RLock()
_scheduler_started = False
_stop_event = threading.Event()


@dataclass
class BackupSettings:
    enabled: bool = True
    backup_dir: str = ""
    keep_count: int = 10
    interval_hours: float = 24.0

    def normalized(self) -> BackupSettings:
        try:
            keep_raw = int(self.keep_count)
        except (TypeError, ValueError):
            keep_raw = 10
        keep = max(1, min(500, keep_raw))
        try:
            interval = float(self.interval_hours)
        except (TypeError, ValueError):
            interval = 24.0
        if interval < 0.25:
            interval = 0.25
        if interval > 24 * 30:
            interval = 24 * 30
        directory = (self.backup_dir or "").strip() or default_backup_dir()
        return BackupSettings(
            enabled=bool(self.enabled),
            backup_dir=str(Path(directory).expanduser()),
            keep_count=keep,
            interval_hours=interval,
        )


def default_backup_dir() -> str:
    env = (os.environ.get("TELEFONBUCH_BACKUP_DIR") or "").strip()
    if env:
        return str(Path(env).expanduser())
    data_dir = (getattr(config, "DATA_DIR", "") or "").strip()
    if data_dir:
        return str(Path(data_dir) / "backups")
    return str(Path(__file__).resolve().parent / "backups")


def default_keep_count() -> int:
    raw = (os.environ.get("TELEFONBUCH_BACKUP_KEEP") or "").strip()
    if raw.isdigit():
        return max(1, min(500, int(raw)))
    return 10


def default_interval_hours() -> float:
    raw = (os.environ.get("TELEFONBUCH_BACKUP_INTERVAL_HOURS") or "").strip()
    try:
        value = float(raw) if raw else 24.0
    except ValueError:
        value = 24.0
    return max(0.25, min(24 * 30, value))


def settings_path() -> Path:
    data_dir = (getattr(config, "DATA_DIR", "") or "").strip()
    if data_dir:
        return Path(data_dir) / "backup_settings.json"
    return Path(__file__).resolve().parent / "backup_settings.json"


def database_path() -> Path:
    name = getattr(config, "DATABASE_NAME", "bsnr_database.db")
    path = Path(name)
    if not path.is_absolute():
        path = Path(__file__).resolve().parent / path
    return path


def load_settings() -> BackupSettings:
    path = settings_path()
    data: dict[str, Any] = {}
    if path.is_file():
        try:
            loaded = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(loaded, dict):
                data = loaded
        except (OSError, json.JSONDecodeError) as exc:
            logger.warning("Backup-Einstellungen unlesbar (%s): %s", path, exc)

    enabled = data.get("enabled")
    if enabled is None:
        enabled = os.environ.get("TELEFONBUCH_BACKUP_AUTO", "1") not in ("0", "false", "False", "no")

    settings = BackupSettings(
        enabled=bool(enabled),
        backup_dir=str(data.get("backup_dir") or default_backup_dir()),
        keep_count=int(data.get("keep_count") or default_keep_count()),
        interval_hours=float(data.get("interval_hours") or default_interval_hours()),
    )
    return settings.normalized()


def save_settings(settings: BackupSettings) -> BackupSettings:
    normalized = settings.normalized()
    ensure_backup_dir(normalized.backup_dir)
    path = settings_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = asdict(normalized)
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return normalized


def ensure_backup_dir(directory: str | Path | None = None) -> Path:
    path = Path(directory or load_settings().backup_dir).expanduser()
    path.mkdir(parents=True, exist_ok=True)
    return path.resolve()


def list_managed_backups(directory: str | Path | None = None) -> list[dict[str, Any]]:
    backup_dir = ensure_backup_dir(directory)
    items: list[dict[str, Any]] = []
    for entry in backup_dir.iterdir():
        if not entry.is_file() or not BACKUP_NAME_RE.match(entry.name):
            continue
        stat = entry.stat()
        items.append(
            {
                "name": entry.name,
                "path": str(entry),
                "size": stat.st_size,
                "mtime": stat.st_mtime,
                "mtime_iso": datetime.fromtimestamp(stat.st_mtime).isoformat(timespec="seconds"),
            }
        )
    items.sort(key=lambda item: item["mtime"], reverse=True)
    return items


def cleanup_old_backups(
    keep_count: int | None = None,
    directory: str | Path | None = None,
) -> list[str]:
    settings = load_settings()
    keep = max(1, int(keep_count if keep_count is not None else settings.keep_count))
    backups = list_managed_backups(directory or settings.backup_dir)
    removed: list[str] = []
    for item in backups[keep:]:
        path = Path(item["path"])
        try:
            path.unlink(missing_ok=True)
            removed.append(path.name)
            logger.info("Altes Backup entfernt: %s", path)
        except OSError as exc:
            logger.warning("Backup konnte nicht gelöscht werden (%s): %s", path, exc)
    return removed


def create_backup(
    *,
    prefix: str = "Telefonbuch_Backup",
    cleanup: bool = True,
    directory: str | Path | None = None,
) -> dict[str, Any]:
    """Erstellt ein SQLite-Backup und räumt optional ältere Dateien auf."""
    with _lock:
        settings = load_settings()
        backup_dir = ensure_backup_dir(directory or settings.backup_dir)
        db_path = database_path()
        if not db_path.is_file():
            raise FileNotFoundError(f"Datenbank nicht gefunden: {db_path}")

        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        if prefix == "telefonbuch-pre-update":
            # Kompatibel zu bisherigem Update-Namensschema
            stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
            filename = f"{prefix}-{stamp}.db"
        else:
            filename = f"{prefix}_{stamp}.db"
            if not BACKUP_NAME_RE.match(filename):
                filename = f"Telefonbuch_Backup_{stamp}.db"

        dest = backup_dir / filename
        src = sqlite3.connect(str(db_path))
        dst = sqlite3.connect(str(dest))
        try:
            with dst:
                src.backup(dst)
        finally:
            dst.close()
            src.close()

        removed: list[str] = []
        if cleanup:
            removed = cleanup_old_backups(settings.keep_count, backup_dir)

        return {
            "success": True,
            "path": str(dest),
            "name": dest.name,
            "directory": str(backup_dir),
            "removed": removed,
            "keep_count": settings.keep_count,
        }


def latest_backup_mtime(directory: str | Path | None = None) -> float | None:
    backups = list_managed_backups(directory)
    if not backups:
        return None
    return float(backups[0]["mtime"])


def maybe_run_scheduled_backup() -> dict[str, Any] | None:
    settings = load_settings()
    if not settings.enabled:
        return None
    latest = latest_backup_mtime(settings.backup_dir)
    interval_sec = settings.interval_hours * 3600.0
    if latest is not None and (time.time() - latest) < interval_sec:
        return None
    try:
        result = create_backup(prefix="Telefonbuch_Auto", cleanup=True)
        logger.info("Auto-Backup erstellt: %s", result.get("path"))
        return result
    except Exception as exc:  # noqa: BLE001
        logger.warning("Auto-Backup fehlgeschlagen: %s", exc)
        return {"success": False, "error": str(exc)}


def status() -> dict[str, Any]:
    settings = load_settings()
    backups = list_managed_backups(settings.backup_dir)
    latest = backups[0] if backups else None
    now = time.time()
    next_due: float | None = None
    overdue = False
    if settings.enabled:
        # Ohne Backups: sofort fällig (nicht Epoch 1970)
        next_due = float(latest["mtime"]) + settings.interval_hours * 3600.0 if latest else now
        overdue = next_due <= now
    return {
        "settings": asdict(settings),
        "backups": backups,
        "backup_count": len(backups),
        "latest": latest,
        "next_due_at": next_due,
        "overdue": overdue,
        "now": now,
        "database": str(database_path()),
        "settings_file": str(settings_path()),
    }


def _scheduler_loop() -> None:
    # Beim Start kurz warten, dann periodisch prüfen
    _stop_event.wait(15.0)
    while not _stop_event.is_set():
        try:
            maybe_run_scheduled_backup()
        except Exception as exc:  # noqa: BLE001
            logger.warning("Auto-Backup-Scheduler-Fehler: %s", exc)
        _stop_event.wait(300.0)


def start_scheduler() -> None:
    global _scheduler_started
    with _lock:
        if _scheduler_started:
            return
        _scheduler_started = True
        thread = threading.Thread(target=_scheduler_loop, name="telefonbuch-auto-backup", daemon=True)
        thread.start()
        logger.info("Auto-Backup-Scheduler gestartet")
