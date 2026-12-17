"""Telefonbuch Konfiguration (ehem. BSNR-Checker)

Nur sichtbare Bezeichnungen/Branding geändert. Funktionalität & Datenbank-Struktur unverändert.
LDAP/vCard-Netzwerkdienst für Ricoh IM 350F und LAN-Fax.
"""

import os

# Entwicklung (Debug-Modus)
DEBUG = True
HOST = os.environ.get("TELEFONBUCH_HOST", "127.0.0.1")  # 0.0.0.0 für LAN
PORT = int(os.environ.get("TELEFONBUCH_PORT", "5001"))

# Offline-Modus (für Computer ohne Internet)
OFFLINE_MODE = False  # Auf True setzen für Computer ohne Internet

# Produktion (setzen Sie DEBUG auf False für Produktionsumgebung)
# DEBUG = False
# HOST = '0.0.0.0'
# PORT = 80

# Datenbank
DATABASE_NAME = "bsnr_database.db"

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

# Git-Self-Update (KeyManager-Stil). Apply/Restart nur mit diesem Token.
UPDATE_TOKEN = os.environ.get("TELEFONBUCH_UPDATE_TOKEN", "")
UPDATE_SERVICE_NAME = os.environ.get("TELEFONBUCH_SERVICE_NAME", "telefonbuch")
