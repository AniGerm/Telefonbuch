"""Git-basiertes Server-Update für Telefonbuch (Entwickler-Kanal)."""

from __future__ import annotations

import logging
import os
import re
import shutil
import sqlite3
import subprocess
import threading
import time
from pathlib import Path
from typing import Any

import config

logger = logging.getLogger(__name__)

REPO_ROOT = Path(__file__).resolve().parent


def _service_name() -> str:
    return getattr(config, "UPDATE_SERVICE_NAME", None) or "telefonbuch"


def _run_git_cmd(args: list[str], timeout: int = 20) -> tuple[int, str, str]:
    git_bin = shutil.which("git")
    if not git_bin:
        return -1, "", "git ist auf dem Server nicht installiert"
    try:
        proc = subprocess.run(
            [git_bin] + args,
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )
        return proc.returncode, proc.stdout.strip(), proc.stderr.strip()
    except subprocess.TimeoutExpired:
        return -1, "", f"Git-Befehl Timeout nach {timeout}s"
    except Exception as exc:  # noqa: BLE001
        return -1, "", f"Fehler bei Git-Ausführung: {exc}"


def _parse_tag(tag: str) -> tuple[int, int, int, int, str]:
    clean = tag.strip().lstrip("v")
    match = re.match(r"^(\d+)\.(\d+)\.(\d+)(?:[-.]([a-zA-Z0-9_.-]+))?$", clean)
    if not match:
        return (-1, -1, -1, 0, tag)
    maj, min_, pat, pre = match.groups()
    is_stable = 1 if not pre else 0
    return (int(maj), int(min_), int(pat), is_stable, tag)


def _get_sorted_tags() -> list[str]:
    rc, out, _ = _run_git_cmd(["tag", "-l", "--sort=-v:refname", "v*"], timeout=5)
    if rc != 0 or not out:
        return []
    return [line.strip() for line in out.splitlines() if line.strip()]


def get_git_info(channel: str = "stable", *, fetch_remote: bool = True) -> dict[str, Any]:
    """Lokaler Stand vs. Release-Tag oder origin/main."""
    if channel not in ("stable", "prerelease", "dev"):
        channel = "stable"

    rc, stdout, _ = _run_git_cmd(["rev-parse", "--is-inside-work-tree"], timeout=5)
    if rc != 0 or stdout != "true":
        return {
            "is_git_repo": False,
            "error": (
                "Automatische Git-Updates sind hier nicht verfügbar: "
                "Telefonbuch wurde vermutlich als Zip oder .deb installiert. "
                "Für Release-Updates den Kanal „Release (.deb)“ nutzen."
            ),
            "current": None,
            "target": None,
            "update_available": False,
            "channel": channel,
            "changelog": [],
            "available_channels": ["stable", "prerelease", "dev"],
        }

    _, branch, _ = _run_git_cmd(["rev-parse", "--abbrev-ref", "HEAD"], timeout=5)
    branch = branch if branch != "HEAD" else "detached"
    _, commit_hash, _ = _run_git_cmd(["rev-parse", "HEAD"], timeout=5)
    _, commit_short, _ = _run_git_cmd(["rev-parse", "--short", "HEAD"], timeout=5)
    _, commit_date, _ = _run_git_cmd(["log", "-1", "--format=%cd", "--date=iso"], timeout=5)
    _, commit_subject, _ = _run_git_cmd(["log", "-1", "--format=%s"], timeout=5)
    _, describe_ver, _ = _run_git_cmd(["describe", "--tags", "--always"], timeout=5)
    exact_tag_rc, exact_tag, _ = _run_git_cmd(["describe", "--tags", "--exact-match", "HEAD"], timeout=5)
    _, dirty_status, _ = _run_git_cmd(["status", "--porcelain"], timeout=5)
    _, remote_url, _ = _run_git_cmd(["config", "--get", "remote.origin.url"], timeout=5)

    current = {
        "version": describe_ver or commit_short,
        "exact_tag": exact_tag if exact_tag_rc == 0 else None,
        "branch": branch,
        "hash": commit_hash,
        "short": commit_short,
        "date": commit_date,
        "message": commit_subject,
        "is_dirty": bool(dirty_status.strip()),
        "remote_url": remote_url,
    }

    target_info: dict[str, Any] | None = None
    update_available = False
    changelog: list[str] = []
    error_msg: str | None = None

    if fetch_remote:
        fetch_rc, _, fetch_err = _run_git_cmd(["fetch", "--tags", "origin"], timeout=30)
        if fetch_rc != 0:
            error_msg = f"Remote-Abfrage fehlgeschlagen: {fetch_err or 'Netzwerkfehler'}"

    all_tags = _get_sorted_tags()
    active_channel = channel

    if active_channel in ("stable", "prerelease"):
        filtered_tags: list[str] = []
        for tag in all_tags:
            parsed = _parse_tag(tag)
            if parsed[0] < 0:
                continue
            if active_channel == "stable" and parsed[3] == 1 or active_channel == "prerelease":
                filtered_tags.append(tag)

        if filtered_tags:
            latest_tag = filtered_tags[0]
            _, tag_hash, _ = _run_git_cmd(["rev-list", "-n", "1", latest_tag], timeout=5)
            _, tag_short, _ = _run_git_cmd(["rev-parse", "--short", tag_hash], timeout=5)
            _, tag_date, _ = _run_git_cmd(["log", "-1", "--format=%cd", "--date=iso", latest_tag], timeout=5)
            _, tag_msg, _ = _run_git_cmd(["log", "-1", "--format=%s", latest_tag], timeout=5)
            _, tag_annot, _ = _run_git_cmd(["tag", "-l", "--format=%(contents)", latest_tag], timeout=5)

            target_info = {
                "type": "release",
                "tag": latest_tag,
                "is_prerelease": _parse_tag(latest_tag)[3] == 0,
                "hash": tag_hash,
                "short": tag_short,
                "date": tag_date,
                "message": tag_annot.strip() or tag_msg,
            }

            if commit_hash != tag_hash:
                rc_ahead, ahead_str, _ = _run_git_cmd(["rev-list", "--count", f"HEAD..{latest_tag}"], timeout=5)
                if rc_ahead == 0 and ahead_str.isdigit() and int(ahead_str) > 0:
                    update_available = True
                    rc_log, log_out, _ = _run_git_cmd(
                        ["log", f"HEAD..{latest_tag}", "--oneline", "-n", "20"],
                        timeout=5,
                    )
                    if rc_log == 0 and log_out:
                        changelog = [line.strip() for line in log_out.splitlines() if line.strip()]
        else:
            active_channel = "dev"

    if active_channel == "dev":
        target_ref = "origin/main"
        _, remote_hash, _ = _run_git_cmd(["rev-parse", target_ref], timeout=5)
        if remote_hash:
            _, remote_short, _ = _run_git_cmd(["rev-parse", "--short", target_ref], timeout=5)
            _, remote_date, _ = _run_git_cmd(["log", "-1", "--format=%cd", "--date=iso", target_ref], timeout=5)
            _, remote_msg, _ = _run_git_cmd(["log", "-1", "--format=%s", target_ref], timeout=5)
            target_info = {
                "type": "branch",
                "branch": "main",
                "hash": remote_hash,
                "short": remote_short,
                "date": remote_date,
                "message": remote_msg,
            }
            rc_cnt, cnt_str, _ = _run_git_cmd(["rev-list", "--count", f"HEAD..{target_ref}"], timeout=5)
            if rc_cnt == 0 and cnt_str.isdigit() and int(cnt_str) > 0:
                update_available = True
                rc_log, log_out, _ = _run_git_cmd(
                    ["log", f"HEAD..{target_ref}", "--oneline", "-n", "20"],
                    timeout=5,
                )
                if rc_log == 0 and log_out:
                    changelog = [line.strip() for line in log_out.splitlines() if line.strip()]

    return {
        "is_git_repo": True,
        "channel": active_channel if channel == "stable" and active_channel == "dev" and not target_info else channel,
        "available_channels": ["stable", "prerelease", "dev"],
        "current": current,
        "target": target_info,
        "update_available": update_available,
        "changelog": changelog,
        "error": error_msg,
    }


def create_db_backup() -> str | None:
    db_path = REPO_ROOT / getattr(config, "DATABASE_NAME", "bsnr_database.db")
    if not db_path.exists():
        return None

    backup_dir = REPO_ROOT / "backups"
    try:
        backup_dir.mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        logger.warning("Backup-Verzeichnis konnte nicht erstellt werden: %s", exc)
        return None

    stamp = time.strftime("%Y%m%d-%H%M%S")
    backup_path = backup_dir / f"telefonbuch-pre-update-{stamp}.db"
    try:
        src = sqlite3.connect(str(db_path))
        dst = sqlite3.connect(str(backup_path))
        try:
            with dst:
                src.backup(dst)
        finally:
            dst.close()
            src.close()
        logger.info("Datenbank-Backup erstellt: %s", backup_path)
        return str(backup_path)
    except Exception as exc:  # noqa: BLE001
        logger.warning("Datenbank-Backup fehlgeschlagen: %s", exc)
        return None


def rollback_checkout(previous_hash: str) -> str:
    if not previous_hash:
        return ""
    rc, out, err = _run_git_cmd(["checkout", "--force", previous_hash], timeout=30)
    if rc == 0:
        return f"$ git checkout --force {previous_hash}\n{out}\n{err}".strip()
    rc2, out2, err2 = _run_git_cmd(["reset", "--hard", previous_hash], timeout=30)
    return (
        f"$ git checkout --force {previous_hash}\n{out}\n{err}\n$ git reset --hard {previous_hash}\n{out2}\n{err2}"
    ).strip()


def trigger_delayed_service_restart(delay: float = 1.5) -> None:
    def _restart() -> None:
        time.sleep(delay)
        systemctl = shutil.which("systemctl")
        if systemctl:
            res = subprocess.run(
                [systemctl, "restart", _service_name()],
                capture_output=True,
                check=False,
            )
            if res.returncode == 0:
                return
            sudo = shutil.which("sudo")
            if sudo:
                res = subprocess.run(
                    [sudo, "-n", systemctl, "restart", _service_name()],
                    capture_output=True,
                    check=False,
                )
                if res.returncode == 0:
                    return
        os._exit(1)

    threading.Thread(target=_restart, daemon=True).start()


def apply_update(
    channel: str = "stable",
    target_tag: str | None = None,
    *,
    run_schema_init: Any | None = None,
) -> dict[str, Any]:
    """Führt Backup → git checkout/pull → pip → Schema-Init → Restart aus."""
    if channel not in ("stable", "prerelease", "dev"):
        channel = "stable"

    status = get_git_info(channel=channel, fetch_remote=True)
    if not status["is_git_repo"]:
        raise RuntimeError(status.get("error") or "Automatische Updates sind in dieser Installation nicht verfügbar.")

    current_data = status.get("current") or {}
    current_hash = current_data.get("hash", "")
    logs: list[str] = []

    backup_path = create_db_backup()
    if backup_path:
        logs.append(f"Datenbank-Backup erstellt: {backup_path}")
    else:
        logs.append("Warnung: Kein Datenbank-Backup erstellt.")

    try:
        if channel in ("stable", "prerelease") or target_tag:
            tag_to_checkout = target_tag or (status.get("target") or {}).get("tag")
            if not tag_to_checkout:
                raise RuntimeError("Kein Release-Tag gefunden")
            co_rc, co_out, co_err = _run_git_cmd(["checkout", tag_to_checkout], timeout=30)
            logs.append(f"$ git checkout {tag_to_checkout}\n{co_out}\n{co_err}".strip())
            if co_rc != 0:
                raise RuntimeError(f"git checkout {tag_to_checkout} fehlgeschlagen: {co_err or co_out}")
        else:
            checkout_rc, checkout_out, checkout_err = _run_git_cmd(["checkout", "main"], timeout=15)
            if checkout_rc != 0:
                raise RuntimeError(f"git checkout main fehlgeschlagen: {checkout_err or checkout_out}")
            pull_rc, pull_out, pull_err = _run_git_cmd(["pull", "--ff-only", "origin", "main"], timeout=60)
            logs.append(f"$ git checkout main && git pull --ff-only origin main\n{pull_out}\n{pull_err}".strip())
            if pull_rc != 0:
                raise RuntimeError(f"git pull fehlgeschlagen: {pull_err or pull_out}")

        _, new_hash, _ = _run_git_cmd(["rev-parse", "HEAD"], timeout=5)
        _, new_short, _ = _run_git_cmd(["rev-parse", "--short", "HEAD"], timeout=5)
        _, new_ver, _ = _run_git_cmd(["describe", "--tags", "--always"], timeout=5)

        if current_hash and new_hash and current_hash != new_hash:
            diff_rc, diff_out, _ = _run_git_cmd(["diff", "--name-only", current_hash, new_hash], timeout=10)
            if diff_rc == 0 and "requirements.txt" in diff_out:
                pip_bin = REPO_ROOT / "venv" / "bin" / "pip"
                if pip_bin.exists():
                    try:
                        pip_proc = subprocess.run(
                            [str(pip_bin), "install", "-r", "requirements.txt", "--no-warn-script-location"],
                            cwd=str(REPO_ROOT),
                            capture_output=True,
                            text=True,
                            timeout=180,
                            check=False,
                        )
                        logs.append(f"$ pip install -r requirements.txt\n{pip_proc.stdout}\n{pip_proc.stderr}".strip())
                    except Exception as exc:  # noqa: BLE001
                        logs.append(f"pip install Warnung: {exc}")

        if callable(run_schema_init):
            run_schema_init()
            logs.append("Schema-Init ausgeführt.")

    except Exception:
        rollback_log = rollback_checkout(current_hash)
        if rollback_log:
            logs.append(rollback_log)
        raise

    trigger_delayed_service_restart()
    return {
        "success": True,
        "previous_version": current_data.get("version"),
        "new_version": new_ver or new_short,
        "new_hash": new_hash,
        "backup": backup_path,
        "logs": logs,
        "restarting": True,
    }


def token_configured() -> bool:
    return bool((getattr(config, "UPDATE_TOKEN", "") or "").strip())


def verify_update_token(provided: str | None) -> bool:
    expected = (getattr(config, "UPDATE_TOKEN", "") or "").strip()
    if not expected:
        return False
    return (provided or "").strip() == expected
