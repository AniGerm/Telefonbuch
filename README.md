# Telefonbuch

Kontakte im Browser pflegen. Dieselbe SQLite-Datenbank wird als **LDAP-Verzeichnis** (Ricoh IM 350F Online-Telefonbuch, LAN-Fax) und als **vCard-Export** bereitgestellt.

## Installation (Ubuntu, empfohlen: .deb)

1. Unter [Releases](https://github.com/AniGerm/Telefonbuch/releases) die Datei `Telefonbuch-*-amd64.deb` laden.
2. Installieren:

```bash
sudo apt install -y ./Telefonbuch-1.0.3-amd64.deb
# oder:
sudo dpkg -i Telefonbuch-*-amd64.deb
sudo apt-get install -f -y
```

3. Dienst läuft als `telefonbuch` auf Port **5001**, LDAP **389** (Fallback 3389).
4. Update-Passwort steht in `/etc/telefonbuch.env` (`TELEFONBUCH_UPDATE_TOKEN`).
5. Web-UI: `http://SERVER-IP:5001` — LDAP-Hilfe: `/directory`

Daten liegen unter `/var/lib/telefonbuch/` (bleiben bei Updates erhalten).

### Alte Zip-/Hand-Installation entfernen

```bash
sudo systemctl stop telefonbuch 2>/dev/null || true
sudo systemctl disable telefonbuch 2>/dev/null || true
sudo rm -f /etc/systemd/system/telefonbuch.service /etc/sudoers.d/telefonbuch
sudo systemctl daemon-reload
pkill -f 'Telefonbuch.*/app.py' 2>/dev/null || true
rm -rf ~/Downloads/Telefonbuch-* /opt/telefonbuch
# optional Backup der DB behalten:
# cp /pfad/zur/bsnr_database.db ~/telefonbuch-backup.db
```

## Entwicklung (ohne .deb)

```bash
python3 -m venv venv
venv/bin/pip install -r requirements.txt
venv/bin/python app.py
```

Netzwerk: `./start_netzwerk_server.sh` (vorher ggf. `sed -i 's/\r$//' start_netzwerk_server.sh`).

Optional manuell systemd: `deploy/telefonbuch.service` (Pfade anpassen).

## Software-Update

Unter **Backup & Restore**:

- Kanal **Release (.deb)**: prüft GitHub Releases, lädt `Telefonbuch-*.deb`, installiert per `pkexec` (Passwort-Dialog).
- Kanal **Git (Entwickler)**: nur bei Git-Klon.

Einspielen braucht das Update-Passwort (`TELEFONBUCH_UPDATE_TOKEN`).

## Automatische Backups

Unter **Backup & Restore** einstellbar:

- Verzeichnis (Standard: `/var/lib/telefonbuch/backups` bzw. `./backups`)
- Anzahl zu behaltender Backups (ältere werden gelöscht)
- Intervall in Stunden

Alternativ per Umgebung: `TELEFONBUCH_BACKUP_DIR`, `TELEFONBUCH_BACKUP_KEEP`, `TELEFONBUCH_BACKUP_INTERVAL_HOURS`, `TELEFONBUCH_BACKUP_AUTO`.

## Ricoh IM 350F

1. Telefonbuch starten, `/directory` öffnen
2. WIM: LDAP Server (IP, Port, Search Base `ou=contacts,dc=telefonbuch,dc=lan`)
3. Auth Off oder Cleartext + Readonly-User (`cn=readonly,dc=telefonbuch,dc=lan` / `telefonbuch`)
4. Attribute: `cn`, `mail`, `facsimileTelephoneNumber`, `o`, `ou`
5. Connection Test, dann **LDAP Search = On**

## Entwicklung / Pre-commit

```bash
venv/bin/pip install ruff mypy pre-commit bandit
venv/bin/pre-commit install
venv/bin/pre-commit install --hook-type pre-push
venv/bin/pre-commit run --all-files
```

`.deb` lokal bauen: `bash scripts/build_deb.sh` → `dist/Telefonbuch-*-amd64.deb`

## Tests

```bash
venv/bin/python -m unittest discover -s tests -q
```
