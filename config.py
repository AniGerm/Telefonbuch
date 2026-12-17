"""Telefonbuch Konfiguration (ehem. BSNR-Checker)

Nur sichtbare Bezeichnungen/Branding geändert. Funktionalität & Datenbank-Struktur unverändert.
LDAP/vCard-Netzwerkdienst für Ricoh IM 350F und LAN-Fax.
"""

import os
from pathlib import Path

# Entwicklung (Debug-Modus). .deb setzt TELEFONBUCH_DEBUG=0 in /etc/telefonbuch.env
DEBUG = os.environ.get("TELEFONBUCH_DEBUG", "1") not in ("0", "false", "False", "no")

HOST = os.environ.get("TELEFONBUCH_HOST", "127.0.0.1")  # 0.0.0.0 für LAN
PORT = int(os.environ.get("TELEFONBUCH_PORT", "5001"))

# Offline-Modus (für Computer ohne Internet)
OFFLINE_MODE = False

# Datenverzeichnis / Datenbank (.deb: /var/lib/telefonbuch)
DATA_DIR = os.environ.get("TELEFONBUCH_DATA_DIR", "")
_default_db = "bsnr_database.db"
if DATA_DIR:
    Path(DATA_DIR).mkdir(parents=True, exist_ok=True)
    _default_db = str(Path(DATA_DIR) / "bsnr_database.db")
DATABASE_NAME = os.environ.get("TELEFONBUCH_DATABASE", _default_db)

# Sicherheit (nur für Produktion wichtig)
SECRET_KEY = os.environ.get("TELEFONBUCH_SECRET_KEY", "ihr-geheimer-schluessel-hier-aendern")

# LDAP-Verzeichnis (Ricoh Online-Telefonbuch + LAN-Fax)
LDAP_ENABLED = os.environ.get("TELEFONBUCH_LDAP_ENABLED", "1") not in ("0", "false", "False", "no")
LDAP_HOST = os.environ.get("TELEFONBUCH_LDAP_HOST", "0.0.0.0")
LDAP_PORT = int(os.environ.get("TELEFONBUCH_LDAP_PORT", "389"))
LDAP_FALLBACK_PORT = int(os.environ.get("TELEFONBUCH_LDAP_FALLBACK_PORT", "3389"))
LDAP_BASE_DN = os.environ.get("TELEFONBUCH_LDAP_BASE_DN", "dc=telefonbuch,dc=lan")
LDAP_CONTACTS_DN = os.environ.get("TELEFONBUCH_LDAP_CONTACTS_DN", "ou=contacts,dc=telefonbuch,dc=lan")
LDAP_BIND_DN = os.environ.get("TELEFONBUCH_LDAP_BIND_DN", "cn=readonly,dc=telefonbuch,dc=lan")
LDAP_BIND_PASSWORD = os.environ.get("TELEFONBUCH_LDAP_PASSWORD", "telefonbuch")

# Updates: lokales Passwort für Apply/Restart; .deb über GitHub Releases
UPDATE_TOKEN = os.environ.get("TELEFONBUCH_UPDATE_TOKEN", "")
UPDATE_SERVICE_NAME = os.environ.get("TELEFONBUCH_SERVICE_NAME", "telefonbuch")
UPDATE_CACHE_DIR = os.environ.get("TELEFONBUCH_UPDATE_CACHE", "")
GITHUB_REPO = os.environ.get("TELEFONBUCH_GITHUB_REPO", "AniGerm/Telefonbuch")
GITHUB_TOKEN = os.environ.get("TELEFONBUCH_GITHUB_TOKEN", "") or os.environ.get("GITHUB_TOKEN", "")
