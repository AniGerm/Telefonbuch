"""GitHub Releases: Telefonbuch-*.deb prüfen, laden und per sudo installieren."""

from __future__ import annotations

import json
import logging
import os
import re
import subprocess
import threading
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import config

logger = logging.getLogger(__name__)

DEB_NAME_RE = re.compile(r"^Telefonbuch-.*\.deb$", re.IGNORECASE)
APPLY_UPDATE = Path("/usr/lib/telefonbuch/apply-update.sh")
GITHUB_REPO = getattr(config, "GITHUB_REPO", "AniGerm/Telefonbuch")

_lock = threading.Lock()
_state: dict[str, Any] = {
    "phase": "idle",
    "current_version": None,
    "latest_version": None,
    "available": False,
    "deb_name": None,
    "deb_url": None,
    "deb_size": 0,
    "download_path": None,
    "download_percent": 0,
    "error": None,
    "checked_at": None,
}


@dataclass(frozen=True)
class DebReleaseInfo:
    version: str
    deb_url: str
    deb_name: str
    size: int


def is_version_newer(remote: str, local: str) -> bool:
    def parse(v: str) -> list[int]:
        parts = re.sub(r"^[vV]", "", (v or "").strip()).split(".")
        out: list[int] = []
        for p in parts:
            m = re.match(r"^(\d+)", p)
            out.append(int(m.group(1)) if m else 0)
        return out

    a, b = parse(remote), parse(local)
    n = max(len(a), len(b))
    a += [0] * (n - len(a))
    b += [0] * (n - len(b))
    return a > b


def get_app_version() -> str:
    env = (os.environ.get("APP_VERSION") or "").strip()
    if env:
        return env.lstrip("vV")
    version_file = Path(__file__).resolve().parent / "VERSION"
    if version_file.is_file():
        return version_file.read_text(encoding="utf-8").strip().lstrip("vV")
    return "0.0.0"


def packaged_install() -> bool:
    return APPLY_UPDATE.is_file() or Path("/opt/telefonbuch/app.py").is_file()


def _api_headers() -> dict[str, str]:
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": "Telefonbuch-Updater",
        "X-GitHub-Api-Version": "2022-11-28",
    }
    token = (getattr(config, "GITHUB_TOKEN", "") or os.environ.get("GITHUB_TOKEN") or "").strip()
    if token:
        headers["Authorization"] = f"Bearer {token}"
    return headers


def find_deb_asset(assets: list[dict[str, Any]] | None) -> dict[str, Any] | None:
    for asset in assets or []:
        name = str(asset.get("name") or "")
        if DEB_NAME_RE.match(name):
            return asset
    return None


def release_to_deb_info(release: dict[str, Any]) -> DebReleaseInfo | None:
    asset = find_deb_asset(release.get("assets") if isinstance(release, dict) else None)
    if not asset:
        return None
    tag = str(release.get("tag_name") or "").lstrip("vV")
    # Public releases: browser_download_url; private: API asset URL
    url = str(asset.get("browser_download_url") or asset.get("url") or "")
    return DebReleaseInfo(
        version=tag,
        deb_url=url,
        deb_name=str(asset.get("name") or ""),
        size=int(asset.get("size") or 0),
    )


def fetch_latest_deb_release() -> DebReleaseInfo | None:
    url = f"https://api.github.com/repos/{GITHUB_REPO}/releases/latest"
    req = urllib.request.Request(url, headers=_api_headers())
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:  # nosec B310 - https API only
            payload = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        if exc.code == 404:
            raise RuntimeError("Kein GitHub-Release gefunden.") from exc
        if exc.code in (401, 403):
            raise RuntimeError(f"GitHub-Zugriff verweigert ({exc.code}). Bei privatem Repo Token setzen.") from exc
        raise RuntimeError(f"GitHub-Abfrage fehlgeschlagen ({exc.code}).") from exc
    except urllib.error.URLError as exc:
        raise RuntimeError(f"Netzwerkfehler bei Update-Prüfung: {exc.reason}") from exc
    return release_to_deb_info(payload)


def _set_state(**kwargs: Any) -> dict[str, Any]:
    with _lock:
        _state.update(kwargs)
        return dict(_state)


def get_status() -> dict[str, Any]:
    with _lock:
        snap = dict(_state)
    snap["current_version"] = get_app_version()
    snap["repo"] = GITHUB_REPO
    snap["mode"] = "deb"
    snap["packaged"] = packaged_install()
    snap["apply_helper"] = APPLY_UPDATE.is_file()
    return snap


def check_for_update() -> dict[str, Any]:
    _set_state(phase="checking", error=None, download_percent=0)
    try:
        latest = fetch_latest_deb_release()
        current = get_app_version()
        if not latest:
            return _set_state(
                phase="error",
                error="Im neuesten Release fehlt eine Telefonbuch-*.deb Datei.",
                available=False,
                latest_version=None,
                checked_at=time.time(),
            )
        newer = is_version_newer(latest.version, current)
        return _set_state(
            phase="update-available" if newer else "up-to-date",
            available=newer,
            latest_version=latest.version,
            current_version=current,
            deb_name=latest.deb_name if newer else None,
            deb_url=latest.deb_url if newer else None,
            deb_size=latest.size if newer else 0,
            download_path=None,
            download_percent=0,
            error=None,
            checked_at=time.time(),
        )
    except Exception as exc:  # noqa: BLE001
        logger.warning("Update-Check fehlgeschlagen: %s", exc)
        return _set_state(
            phase="error",
            error=str(exc),
            available=False,
            checked_at=time.time(),
        )


def _cache_dir() -> Path:
    raw = getattr(config, "UPDATE_CACHE_DIR", None) or os.environ.get("TELEFONBUCH_UPDATE_CACHE")
    candidates: list[Path] = []
    if raw:
        candidates.append(Path(raw))
    candidates.append(Path("/var/cache/telefonbuch/updates"))
    candidates.append(Path(__file__).resolve().parent / "backups" / "updates")
    for path in candidates:
        try:
            path.mkdir(parents=True, exist_ok=True)
            probe = path / ".write-test"
            probe.write_text("ok", encoding="utf-8")
            probe.unlink(missing_ok=True)
            return path
        except OSError:
            continue
    raise RuntimeError("Kein beschreibbares Update-Cache-Verzeichnis gefunden")


def download_update() -> dict[str, Any]:
    status = get_status()
    if not status.get("available") or not status.get("deb_url") or not status.get("deb_name"):
        return _set_state(phase="error", error="Kein Update zum Herunterladen")

    deb_name = str(status["deb_name"])
    deb_url = str(status["deb_url"])
    dest = _cache_dir() / deb_name
    _set_state(phase="downloading", download_percent=0, error=None, download_path=None)

    headers = _api_headers()
    if "api.github.com" in deb_url and "/assets/" in deb_url:
        headers["Accept"] = "application/octet-stream"

    try:
        if not deb_url.startswith(("https://", "http://")):
            return _set_state(phase="error", error="Ungültige Download-URL")
        req = urllib.request.Request(deb_url, headers=headers)
        with urllib.request.urlopen(req, timeout=180) as resp:  # nosec B310 - http(s) only
            total = int(resp.headers.get("Content-Length") or status.get("deb_size") or 0)
            received = 0
            tmp = dest.with_suffix(dest.suffix + ".part")
            with open(tmp, "wb") as out:
                while True:
                    chunk = resp.read(65536)
                    if not chunk:
                        break
                    out.write(chunk)
                    received += len(chunk)
                    pct = int(received * 100 / total) if total > 0 else 0
                    _set_state(download_percent=min(100, pct))
            tmp.replace(dest)
        return _set_state(
            phase="downloaded",
            download_path=str(dest),
            download_percent=100,
            error=None,
        )
    except Exception as exc:  # noqa: BLE001
        logger.warning("Update-Download fehlgeschlagen: %s", exc)
        try:
            if dest.exists():
                dest.unlink()
        except OSError:
            pass
        return _set_state(phase="error", error=str(exc), download_path=None)


def install_update() -> dict[str, Any]:
    status = get_status()
    path = status.get("download_path")
    if not path or not Path(str(path)).is_file():
        return _set_state(phase="error", error="Update noch nicht heruntergeladen")

    deb_path = str(path)
    if not DEB_NAME_RE.match(Path(deb_path).name):
        return _set_state(phase="error", error="Ungültiger Paketname")

    helper = APPLY_UPDATE if APPLY_UPDATE.is_file() else None
    if not helper:
        return _set_state(
            phase="error",
            error=(
                "Paket-Installation nur in der .deb-Installation verfügbar "
                f"({APPLY_UPDATE} fehlt). Bitte zuerst mit dem .deb installieren."
            ),
        )

    _set_state(phase="installing", error=None)
    log_path = _cache_dir() / "install-update.log"
    cmd = ["sudo", "-n", str(helper), deb_path]
    try:
        proc = subprocess.run(  # noqa: S603
            cmd,
            capture_output=True,
            text=True,
            timeout=300,
            check=False,
        )
        log_body = (
            f"==== {time.strftime('%Y-%m-%dT%H:%M:%S')} telefonbuch update ====\n"
            f"$ {' '.join(cmd)}\n"
            f"exit={proc.returncode}\n"
            f"{proc.stdout or ''}\n{proc.stderr or ''}\n"
        )
        try:
            log_path.write_text(log_body, encoding="utf-8")
        except OSError:
            logger.warning("Update-Log konnte nicht geschrieben werden: %s", log_path)

        if proc.returncode != 0:
            detail = (proc.stderr or proc.stdout or "").strip() or f"exit {proc.returncode}"
            low = detail.lower()
            if (
                "password is required" in low
                or "a password is required" in low
                or "no tty" in low
                or "root-gid" in low
                or "wechsel zur root" in low
                or "sudoers_audit" in low
            ):
                detail = (
                    "sudo aus dem Dienst heraus blockiert (Capabilities/sudoers). "
                    "Bitte einmal manuell installieren: sudo apt install -y ./Telefonbuch-*.deb "
                    "(ab 1.0.11 ist CapabilityBoundingSet entfernt)."
                )
            logger.error("Update-Install fehlgeschlagen: %s", detail)
            return _set_state(phase="error", error=f"Installation fehlgeschlagen: {detail}")

        return _set_state(phase="installed", error=None, available=False)
    except subprocess.TimeoutExpired:
        return _set_state(phase="error", error="Installation hat das Zeitlimit überschritten")
    except Exception as exc:  # noqa: BLE001
        return _set_state(phase="error", error=str(exc))
