# Telefonbuch

Kontakte im Browser pflegen. Dieselbe SQLite-Datenbank wird als **LDAP-Verzeichnis** (Ricoh IM 350F Online-Telefonbuch, LAN-Fax) und als **vCard-Export** bereitgestellt.

## Installation (Linux)

```bash
python3 -m venv venv
venv/bin/pip install -r requirements.txt
```

Optional für Port 389 ohne root:

```bash
sudo cp deploy/telefonbuch.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now telefonbuch
```

## Starten

Lokal (HTTP auf 127.0.0.1:5001, LDAP trotzdem auf 0.0.0.0):

```bash
venv/bin/python app.py
```

Netzwerk:

```bash
chmod +x start_netzwerk_server.sh
./start_netzwerk_server.sh
```

Windows: `start.bat` / `start_netzwerk_server.bat` (HTTP). LDAP ist für diesen Ubuntu-Rechner gedacht.

Web-UI: http://localhost:5001  
Kopiervorlage für den Drucker: http://localhost:5001/directory  
vCard: http://localhost:5001/export/contacts.vcf

LDAP-Port 389, bei fehlender Berechtigung automatisch 3389 (so ohne systemd-Capabilities). Anonyme Suche oder Bind `cn=readonly,dc=telefonbuch,dc=lan` / Passwort `telefonbuch`. Der Drucker muss denselben Port nutzen wie auf `/directory` angezeigt.

## Funktionen

- Kontakt-Suche nach Name, Kategorie, Telefon, Fax, E-Mail
- Kontakte und Kategorien verwalten (inkl. Fax und E-Mail)
- Backup & Restore der SQLite-Datenbank
- LDAP für Ricoh WIM und LAN-Fax
- vCard 3.0 Export

## Ricoh IM 350F

1. Telefonbuch starten, `/directory` öffnen
2. WIM: LDAP Server programmieren (Server-IP, Port, Search Base `ou=contacts,dc=telefonbuch,dc=lan`)
3. Auth Off oder Cleartext + Readonly-User
4. Attribute: `cn`, `mail`, `facsimileTelephoneNumber`, `o`, `ou`
5. Connection Test, dann **LDAP Search = On**

Ohne eigenes Fax-Feld wird die Telefonnummer als `facsimileTelephoneNumber` geliefert.

## Software-Update (Git, KeyManager-Stil)

Voraussetzung: Deployment als Git-Clone mit `origin` (z. B. `github.com/AniGerm/Telefonbuch`).

1. Token setzen, z. B. in der systemd-Unit:
   `Environment=TELEFONBUCH_UPDATE_TOKEN=geheim`
2. Optional passwordless Restart:
   `sudo cp deploy/telefonbuch-sudoers /etc/sudoers.d/telefonbuch`
3. Im Browser unter **Backup & Restore** → „Auf Updates prüfen“ / „Update einspielen“

API:

- `GET /api/system/update/status?channel=stable&fetch=1`
- `POST /api/system/update/apply` mit JSON `{ "token", "channel", "target_tag?" }` oder Header `X-Update-Token`
- `POST /api/system/restart` (ebenfalls Token)

Kanäle: `stable` (neueste `v*`-Tags ohne Suffix), `prerelease`, `dev` (`origin/main`).

## Entwicklung / Pre-commit

```bash
venv/bin/pip install ruff mypy pre-commit bandit
venv/bin/pre-commit install
venv/bin/pre-commit install --hook-type pre-push
venv/bin/pre-commit run --all-files
```

Harness-Core liegt als Submodule unter `harness-core/`.

## Tests

```bash
venv/bin/python -m unittest discover -s tests -q
```

