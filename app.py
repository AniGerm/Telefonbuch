import os
import shutil
import sqlite3
import time

from flask import Flask, Response, jsonify, render_template, request, send_file
from werkzeug.utils import secure_filename

import auto_backup
import config
import github_deb_updates as deb_updates
from categories import (
    category_names,
    ensure_category_schema,
    list_categories,
    resolve_category,
    seed_categories,
)
from contacts import (
    CONTACT_SELECT,
    connect_db,
    contact_from_row,
    create_doctors_table,
    ensure_contact_columns,
    get_contact,
    insert_sample_contacts,
    list_contacts,
    looks_like_bsnr,
    manage_tuple,
    migrate_arzt_types,
)
from ldap_directory import directory_settings
from ldap_server import ldap_status, start_ldap_server
from system_update import (
    apply_update,
    get_git_info,
    trigger_delayed_service_restart,
)
from vcard import contact_to_vcard, contacts_to_vcf

app = Flask(__name__)

# Template-Auto-Reload erzwingen (wichtig für Updates)
app.config["TEMPLATES_AUTO_RELOAD"] = True
app.jinja_env.auto_reload = True
app.config.from_object("config")

# Erzwinge Reload auch bei config-Änderungen
if hasattr(config, "TEMPLATES_AUTO_RELOAD") and config.TEMPLATES_AUTO_RELOAD:
    app.config["TEMPLATES_AUTO_RELOAD"] = True


# Template-Kontext für Offline-Modus / Footer
@app.context_processor
def inject_config():
    return {
        "OFFLINE_MODE": getattr(config, "OFFLINE_MODE", False),
        "APP_VERSION": getattr(config, "APP_VERSION", "0.0.0"),
        "RELEASE_DATE": getattr(config, "RELEASE_DATE", ""),
    }


def init_db():
    conn = connect_db()
    cursor = conn.cursor()

    tables = [table[0] for table in cursor.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()]
    if "doctors" not in tables:
        create_doctors_table(cursor)
    else:
        ensure_contact_columns(cursor)

    ensure_category_schema(cursor)
    seed_categories(cursor)
    migrate_arzt_types(cursor)

    cursor.execute("SELECT COUNT(*) FROM doctors")
    if cursor.fetchone()[0] == 0:
        insert_sample_contacts(cursor)

    conn.commit()
    conn.close()
    reload_fachrichtungen_from_db()


STANDARD_FACHRICHTUNGEN: list[str] = []


@app.route("/")
def index():
    # Offline-Modus unterstützen
    if getattr(config, "OFFLINE_MODE", False):
        return render_template("index_offline.html")
    else:
        return render_template("index.html")


@app.route("/search")
def search():
    query = request.args.get("q", "").strip()
    if not query:
        return jsonify([])

    conn = connect_db()
    cursor = conn.cursor()

    # Erweiterte Fuzzy search - sucht in Name und Fachrichtung
    # Hotfix: Spezielle Behandlung für problematische Begriffe
    exact_match_prefixes = ["urol", "neuro"]
    query_lower = query.lower()

    # Prüfe ob der Suchbegriff problematisch ist
    is_problematic_query = any(query_lower.startswith(prefix) for prefix in exact_match_prefixes)

    if is_problematic_query:
        # Spezielle Suche für Urologie/Neurologie Begriffe
        if query_lower.startswith("urol"):
            # Suche nur in Urologie und Namen
            base_query = f"""
                SELECT {CONTACT_SELECT}
                FROM doctors 
                WHERE name LIKE ? OR LOWER(fachrichtung) LIKE ?
            """
            params = [f"%{query}%", "urologie%"]
        elif query_lower.startswith("neuro"):
            # Suche nur in Neurologie und Namen
            base_query = f"""
                SELECT {CONTACT_SELECT}
                FROM doctors 
                WHERE name LIKE ? OR LOWER(fachrichtung) LIKE ?
            """
            params = [f"%{query}%", "neurologie%"]
    else:
        # Standard Fuzzy Search für alle anderen Begriffe
        search_query = f"%{query}%"

        # Zusätzliche Suche nach einzelnen Wörtern in der Fachrichtung
        query_words = query.lower().split()
        word_conditions = []
        word_params = []

        for word in query_words:
            if len(word) >= 3:  # Nur Wörter mit mindestens 3 Zeichen
                word_conditions.append("LOWER(fachrichtung) LIKE ?")
                word_params.append(f"%{word}%")

        # Basis-Query
        base_query = f"""
            SELECT {CONTACT_SELECT}
            FROM doctors 
            WHERE name LIKE ? OR fachrichtung LIKE ? OR telefon LIKE ? OR fax LIKE ? OR email LIKE ? OR adresse LIKE ? OR bsnr LIKE ?
        """

        # Erweiterte Wort-Suche hinzufügen
        if word_conditions:
            base_query += " OR " + " OR ".join(word_conditions)

        # Parameter zusammenstellen
        params = [
            search_query,
            search_query,
            search_query,
            search_query,
            search_query,
            search_query,
            search_query,
        ] + word_params

    base_query += """
        ORDER BY 
            CASE 
                WHEN LOWER(name) LIKE ? THEN 1
                WHEN LOWER(fachrichtung) LIKE ? THEN 2
                WHEN name LIKE ? THEN 3
                WHEN fachrichtung LIKE ? THEN 4
                ELSE 5
            END,
            name
        LIMIT 15
    """

    # Parameter für ORDER BY hinzufügen
    if is_problematic_query:
        # Für problematische Queries einfachere Sortierung
        params.extend([f"%{query.lower()}%", f"%{query.lower()}%", f"{query}%", f"{query}%"])
    else:
        # Standard Sortierung
        params.extend([f"%{query.lower()}%", f"%{query.lower()}%", f"{query}%", f"{query}%"])

    cursor.execute(base_query, params)

    fetched_rows = cursor.fetchall()

    # --- Post-Filter Logik zur Vermeidung von "inneren" Teilwort-Treffern ---
    # Problemfall: Suchbegriff 'urol' matcht sowohl 'Urologie' (gewünscht) als auch
    # 'Neurologie' (unerwünscht), weil '%urol%' beide trifft. Wir priorisieren
    # Fachrichtungen, die MIT dem Suchbegriff beginnen. Falls solche existieren,
    # unterdrücken wir reine "Innen-Treffer" bei Fachrichtungen. Namens-Treffer
    # bleiben unverändert erhalten.
    q_lower = query.lower()
    # Liste der Fachrichtungen, die mit dem Suchbegriff beginnen
    starting_matches_ids = set(row[0] for row in fetched_rows if (row[2] or "").lower().startswith(q_lower))

    # Nur anwenden, wenn wir mindestens einen Start-Treffer UND mindestens einen
    # sonstigen Fachrichtungs-Teiltreffer haben (Heuristik, damit allgemeine
    # Substring-Suche nicht komplett verloren geht, wenn es keinen Start-Treffer gibt)
    if starting_matches_ids:

        def is_allowed(row):
            fach = (row[2] or "").lower()
            name = (row[1] or "").lower()
            if row[0] in starting_matches_ids:
                return True  # expliziter Start-Treffer Fachrichtung
            # Name-Treffer behalten (damit z.B. Arztname 'Dr. Neuro ...' bei 'neu' bleibt)
            if q_lower in name:
                return True
            # Fachrichtung enthält zwar substring, beginnt aber nicht damit -> raus
            return q_lower not in fach

        filtered_rows = [row for row in fetched_rows if is_allowed(row)]
    else:
        filtered_rows = fetched_rows  # Keine Start-Treffer -> alles lassen

    results = []
    seen_ids = set()  # Duplikate vermeiden

    for row in filtered_rows:
        if row[0] not in seen_ids:
            seen_ids.add(row[0])
            results.append(contact_from_row(row))

    conn.close()
    return jsonify(results)


@app.route("/manage")
def manage():
    doctors = [manage_tuple(contact) for contact in list_contacts()]
    categories = list_categories()
    return render_template(
        "manage.html",
        doctors=doctors,
        fachrichtungen=[item["name"] for item in categories],
        categories=categories,
    )


@app.route("/add_doctor", methods=["POST"])
def add_doctor():
    data = request.json or {}
    typ = "arzt" if (data.get("typ") or "").strip().lower() == "arzt" else "sonstiges"
    if looks_like_bsnr(data.get("bsnr")):
        typ = "arzt"
    try:
        category = resolve_category(data.get("fachrichtung") or "", kind=typ)
    except ValueError as exc:
        return jsonify({"success": False, "message": str(exc)}), 400
    hint_value = (data.get("bsnr") or "").strip()
    if not hint_value:
        hint_value = f"HINW-AUTO-{int(time.time() * 1000)}"
    conn = connect_db()
    cursor = conn.cursor()
    cursor.execute(
        """
        INSERT INTO doctors (name, fachrichtung, bsnr, betriebsstaette, adresse, telefon, fax, email, typ)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            data["name"],
            category,
            hint_value,
            data.get("betriebsstaette", ""),
            data.get("adresse", ""),
            data.get("telefon", ""),
            data.get("fax", ""),
            data.get("email", ""),
            typ,
        ),
    )
    conn.commit()
    new_id = cursor.lastrowid
    conn.close()
    reload_fachrichtungen_from_db()
    return jsonify({"success": True, "id": new_id, "fachrichtung": category, "typ": typ})


@app.route("/update_doctor/<int:doctor_id>", methods=["POST"])
def update_doctor(doctor_id):
    data = request.json or {}
    typ = "arzt" if (data.get("typ") or "").strip().lower() == "arzt" else "sonstiges"
    if looks_like_bsnr(data.get("bsnr")):
        typ = "arzt"
    try:
        category = resolve_category(data.get("fachrichtung") or "", kind=typ)
    except ValueError as exc:
        return jsonify({"success": False, "message": str(exc)}), 400
    hint_value = (data.get("bsnr") or "").strip()
    if not hint_value:
        hint_value = f"HINW-AUTO-{int(time.time() * 1000)}"
    conn = connect_db()
    cursor = conn.cursor()
    cursor.execute(
        """
        UPDATE doctors 
        SET name=?, fachrichtung=?, bsnr=?, betriebsstaette=?, adresse=?, telefon=?, fax=?, email=?, typ=?, updated_at=CURRENT_TIMESTAMP
        WHERE id=?
    """,
        (
            data["name"],
            category,
            hint_value,
            data.get("betriebsstaette", ""),
            data.get("adresse", ""),
            data.get("telefon", ""),
            data.get("fax", ""),
            data.get("email", ""),
            typ,
            doctor_id,
        ),
    )
    conn.commit()
    conn.close()
    reload_fachrichtungen_from_db()
    return jsonify({"success": True, "fachrichtung": category, "typ": typ})


@app.route("/delete_doctor/<int:doctor_id>", methods=["DELETE"])
def delete_doctor(doctor_id):
    conn = connect_db()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM doctors WHERE id=?", (doctor_id,))
    conn.commit()
    conn.close()

    return jsonify({"success": True})


@app.route("/print_list/<path:fachrichtung>")
def print_list(fachrichtung):
    # URL-Dekodierung für Fachrichtungen mit Sonderzeichen
    from urllib.parse import unquote

    fachrichtung = unquote(fachrichtung)
    conn = connect_db()
    cursor = conn.cursor()

    # Exakte / eindeutige Fachrichtungsauflösung
    cursor.execute("SELECT DISTINCT fachrichtung FROM doctors WHERE LOWER(fachrichtung)=LOWER(?)", (fachrichtung,))
    exact = cursor.fetchone()
    if exact:
        normalized_fach = exact[0]
    else:
        cursor.execute(
            "SELECT DISTINCT fachrichtung FROM doctors WHERE LOWER(fachrichtung) LIKE LOWER(? || '%')", (fachrichtung,)
        )
        prefix_hits = [row[0] for row in cursor.fetchall()]
        normalized_fach = prefix_hits[0] if len(prefix_hits) == 1 else fachrichtung

    # Strikte Gleichheit
    cursor.execute(
        f"""
        SELECT {CONTACT_SELECT}
        FROM doctors
        WHERE LOWER(fachrichtung) = LOWER(?)
        ORDER BY name
    """,
        (normalized_fach,),
    )
    doctors = [contact_from_row(r) for r in cursor.fetchall()]

    # Letzter Versuch mit Prefix (nur wenn bisher leer und keine eindeutige Zuordnung gelang)
    if not doctors and normalized_fach == fachrichtung:
        cursor.execute(
            f"""
            SELECT {CONTACT_SELECT}
            FROM doctors
            WHERE LOWER(fachrichtung) LIKE LOWER(? || '%')
            ORDER BY name
        """,
            (fachrichtung,),
        )
        doctors = [contact_from_row(r) for r in cursor.fetchall()]
        if doctors:
            normalized_fach = doctors[0]["fachrichtung"]
    conn.close()
    return render_template("print_list.html", doctors=doctors, fachrichtung=normalized_fach)


@app.route("/print_contact/<int:doctor_id>")
def print_contact(doctor_id):
    doctor = get_contact(doctor_id, hide_auto_hint=False)
    return render_template("print_contact.html", doctor=doctor)


@app.route("/autocomplete_fachrichtung")
def autocomplete_fachrichtung():
    query = request.args.get("q", "").strip().lower()
    if not query:
        return jsonify(STANDARD_FACHRICHTUNGEN[:5])

    # Erweiterte Fuzzy matching für Fachrichtungen
    matches = []
    query_words = query.split()

    for fach in STANDARD_FACHRICHTUNGEN:
        fach_lower = fach.lower()

        # Direkte Übereinstimmung (höchste Priorität)
        if query in fach_lower:
            if fach not in matches:
                matches.insert(0, fach)

        # Wort-basierte Suche für zusammengesetzte Fachrichtungen
        elif len(query_words) > 0:
            for word in query_words:
                if len(word) >= 3 and word in fach_lower:
                    if fach not in matches:
                        matches.append(fach)
                    break

    # Entferne Duplikate und begrenze auf 8 Ergebnisse
    unique_matches = []
    for match in matches:
        if match not in unique_matches:
            unique_matches.append(match)

    return jsonify(unique_matches[:8])


def _vcard_response(body: str, filename: str) -> Response:
    return Response(
        body,
        mimetype="text/vcard; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@app.route("/export/contacts.vcf")
def export_contacts_vcf():
    return _vcard_response(contacts_to_vcf(list_contacts()), "telefonbuch.vcf")


@app.route("/export/contact/<int:doctor_id>.vcf")
def export_contact_vcf(doctor_id):
    contact = get_contact(doctor_id)
    if not contact:
        return jsonify({"success": False, "message": "Kontakt nicht gefunden"}), 404
    return _vcard_response(contact_to_vcard(contact), f"kontakt-{doctor_id}.vcf")


@app.route("/directory")
def directory():
    status = ldap_status()
    settings = directory_settings(bound_port=status.get("port"), ldap_error=status.get("error") or "")
    settings["ldap_running"] = bool(status.get("running"))
    return render_template("directory.html", d=settings)


# === FACHRICHTUNGEN VERWALTUNG ===
@app.route("/manage_fachrichtungen")
def manage_fachrichtungen():
    conn = connect_db()
    cursor = conn.cursor()

    # Fachrichtungen mit Anzahl der verwendenden Ärzte
    cursor.execute("""
        SELECT f.id, f.name, f.created_at, COUNT(d.id) as doctor_count, f.kind
        FROM fachrichtungen f
        LEFT JOIN doctors d ON LOWER(d.fachrichtung) = LOWER(f.name)
        GROUP BY f.id, f.name, f.created_at, f.kind
        ORDER BY CASE WHEN f.kind = 'arzt' THEN 0 ELSE 1 END, f.name
    """)
    fachrichtungen = cursor.fetchall()
    conn.close()
    return render_template("manage_fachrichtungen.html", fachrichtungen=fachrichtungen)


@app.route("/api/fachrichtung/<int:fachrichtung_id>/contacts")
def api_fachrichtung_contacts(fachrichtung_id):
    conn = connect_db()
    cursor = conn.cursor()
    cursor.execute("SELECT id, name FROM fachrichtungen WHERE id = ?", (fachrichtung_id,))
    row = cursor.fetchone()
    if not row:
        conn.close()
        return jsonify({"success": False, "message": "Kategorie nicht gefunden"}), 404
    category_id, category_name = row[0], row[1]
    cursor.execute(
        f"SELECT {CONTACT_SELECT} FROM doctors WHERE LOWER(fachrichtung) = LOWER(?) ORDER BY name",
        (category_name,),
    )
    contacts = [contact_from_row(r) for r in cursor.fetchall()]
    conn.close()
    return jsonify(
        {
            "success": True,
            "category_id": category_id,
            "category_name": category_name,
            "contacts": contacts,
            "contact_count": len(contacts),
        }
    )


@app.route("/add_fachrichtung", methods=["POST"])
def add_fachrichtung():
    payload = request.json or {}
    name = (payload.get("name") or "").strip()
    kind = "arzt" if (payload.get("kind") or "").strip().lower() == "arzt" else "sonstiges"
    if not name:
        return jsonify({"success": False, "message": "Name ist erforderlich"})
    existing = {item.casefold(): item for item in category_names()}
    if name.casefold() in existing:
        return jsonify({"success": False, "message": f"Kategorie existiert bereits: {existing[name.casefold()]}"})
    resolve_category(name, kind=kind)
    reload_fachrichtungen_from_db()
    return jsonify({"success": True, "name": name})


@app.route("/update_fachrichtung/<int:fachrichtung_id>", methods=["POST"])
def update_fachrichtung(fachrichtung_id):
    name = request.json.get("name", "").strip()

    if not name:
        return jsonify({"success": False, "message": "Name ist erforderlich"})

    conn = connect_db()
    cursor = conn.cursor()

    try:
        # Alten Namen für Update der STANDARD_FACHRICHTUNGEN merken
        cursor.execute("SELECT name FROM fachrichtungen WHERE id = ?", (fachrichtung_id,))
        old_name = cursor.fetchone()

        cursor.execute(
            "UPDATE fachrichtungen SET name = ?, updated_at = CURRENT_TIMESTAMP WHERE id = ?", (name, fachrichtung_id)
        )
        if old_name and old_name[0] != name:
            cursor.execute(
                "UPDATE doctors SET fachrichtung = ? WHERE LOWER(fachrichtung) = LOWER(?)",
                (name, old_name[0]),
            )
        conn.commit()

        # STANDARD_FACHRICHTUNGEN aktualisieren
        reload_fachrichtungen_from_db()

        return jsonify({"success": True})
    except sqlite3.IntegrityError:
        return jsonify({"success": False, "message": "Fachrichtung existiert bereits"})
    finally:
        conn.close()


@app.route("/delete_fachrichtung/<int:fachrichtung_id>", methods=["DELETE"])
def delete_fachrichtung(fachrichtung_id):
    payload = request.get_json(silent=True) or {}
    delete_contacts = bool(payload.get("delete_contacts")) or (request.args.get("delete_contacts") or "") in (
        "1",
        "true",
        "yes",
    )

    conn = connect_db()
    cursor = conn.cursor()

    cursor.execute("SELECT name FROM fachrichtungen WHERE id = ?", (fachrichtung_id,))
    fach_result = cursor.fetchone()
    if not fach_result:
        conn.close()
        return jsonify({"success": False, "message": "Kategorie nicht gefunden"}), 404

    category_name = fach_result[0]
    cursor.execute(
        "SELECT id, name FROM doctors WHERE LOWER(fachrichtung) = LOWER(?) ORDER BY name",
        (category_name,),
    )
    contacts = cursor.fetchall()

    if contacts and not delete_contacts:
        conn.close()
        names = [row[1] for row in contacts]
        preview = ", ".join(names[:5])
        if len(names) > 5:
            preview += f" und {len(names) - 5} weitere"
        return jsonify(
            {
                "success": False,
                "needs_confirm": True,
                "contact_count": len(names),
                "contacts": names[:20],
                "message": (
                    f"In der Kategorie „{category_name}“ sind {len(names)} Kontakt(e) "
                    f"({preview}). Zum endgültigen Löschen von Kategorie und allen Kontakten bestätigen."
                ),
            }
        )

    deleted_contacts = 0
    if contacts and delete_contacts:
        cursor.execute("DELETE FROM doctors WHERE LOWER(fachrichtung) = LOWER(?)", (category_name,))
        deleted_contacts = cursor.rowcount if cursor.rowcount is not None else len(contacts)

    cursor.execute("DELETE FROM fachrichtungen WHERE id = ?", (fachrichtung_id,))
    conn.commit()
    conn.close()
    reload_fachrichtungen_from_db()
    msg = "Kategorie gelöscht."
    if deleted_contacts:
        msg = f"Kategorie gelöscht und {deleted_contacts} Kontakt(e) entfernt."
    return jsonify({"success": True, "deleted_contacts": deleted_contacts, "message": msg})


@app.route("/add_category_inline", methods=["POST"])
def add_category_inline():
    data = request.json or {}
    name = (data.get("name") or "").strip()
    if not name:
        return jsonify({"success": False, "error": "Name fehlt"}), 400
    kind = "arzt" if (data.get("kind") or "").strip().lower() == "arzt" else "sonstiges"
    before = {item.casefold() for item in category_names()}
    canonical = resolve_category(name, kind=kind)
    reload_fachrichtungen_from_db()
    return jsonify({"success": True, "created": name.casefold() not in before, "name": canonical})


@app.route("/api/system/update/status")
def api_update_status():
    """Standard: GitHub-.deb prüfen. channel=dev → optional Git-Stand."""
    channel = (request.args.get("channel") or "stable").strip().lower()
    fetch = (request.args.get("fetch") or "1").strip().lower() not in ("0", "false", "no")

    if channel == "dev":
        info = get_git_info(channel="dev", fetch_remote=fetch)
        info["mode"] = "git"
        return jsonify(info)

    if fetch:
        deb_updates.check_for_update()
    status = deb_updates.get_status()
    return jsonify(
        {
            "mode": "deb",
            "is_git_repo": False,
            "packaged": status.get("packaged"),
            "apply_helper": status.get("apply_helper"),
            "update_available": bool(status.get("available")),
            "current": {"version": status.get("current_version")},
            "target": (
                {
                    "type": "release",
                    "tag": f"v{status.get('latest_version')}",
                    "message": status.get("deb_name") or "",
                }
                if status.get("latest_version")
                else None
            ),
            "phase": status.get("phase"),
            "error": status.get("error"),
            "repo": status.get("repo"),
            "download_percent": status.get("download_percent"),
            "available_channels": ["stable", "dev"],
            "channel": "stable",
        }
    )


@app.route("/api/system/update/apply", methods=["POST"])
def api_update_apply():
    payload = request.json or {}
    channel = (payload.get("channel") or "stable").strip().lower()

    if channel == "dev":
        target_tag = (payload.get("target_tag") or "").strip() or None
        try:
            result = apply_update(channel="dev", target_tag=target_tag, run_schema_init=init_db)
            return jsonify(result)
        except Exception as exc:
            print(f"Update (git) fehlgeschlagen: {exc}", flush=True)
            return jsonify({"success": False, "message": str(exc)}), 500

    try:
        status = deb_updates.check_for_update()
        if not status.get("available"):
            msg = status.get("error") or "Kein neueres .deb-Release verfügbar"
            print(f"Update abgebrochen: {msg}", flush=True)
            return jsonify({"success": False, "message": msg}), 400
        downloaded = deb_updates.download_update()
        if downloaded.get("phase") != "downloaded":
            msg = downloaded.get("error") or "Download fehlgeschlagen"
            print(f"Update-Download fehlgeschlagen: {msg}", flush=True)
            return jsonify({"success": False, "message": msg}), 500
        installed = deb_updates.install_update()
        if installed.get("phase") != "installed":
            msg = installed.get("error") or "Install fehlgeschlagen"
            print(f"Update-Install fehlgeschlagen: {msg}", flush=True)
            return jsonify({"success": False, "message": msg}), 500
        # Neustart erst NACH der HTTP-Antwort (Skript startet den Dienst nicht mehr selbst)
        trigger_delayed_service_restart(delay=1.0)
        return jsonify(
            {
                "success": True,
                "mode": "deb",
                "new_version": status.get("latest_version"),
                "restarting": True,
                "message": "Update installiert. Der Dienst startet neu…",
            }
        )
    except Exception as exc:
        print(f"Update fehlgeschlagen: {exc}", flush=True)
        return jsonify({"success": False, "message": str(exc)}), 500


@app.route("/api/system/restart", methods=["POST"])
def api_system_restart():
    trigger_delayed_service_restart(delay=0.5)
    return jsonify({"success": True, "restarting": True})


# === BACKUP & RESTORE ===
@app.route("/backup_restore")
def backup_restore():
    return render_template("backup_restore.html")


@app.route("/api/backup/status")
def api_backup_status():
    return jsonify(auto_backup.status())


@app.route("/api/backup/settings", methods=["GET", "POST"])
def api_backup_settings():
    if request.method == "GET":
        return jsonify({"success": True, **auto_backup.status()})

    payload = request.get_json(silent=True) or {}
    current = auto_backup.load_settings()
    try:
        keep = payload.get("keep_count", current.keep_count)
        interval = payload.get("interval_hours", current.interval_hours)
        updated = auto_backup.BackupSettings(
            enabled=bool(payload.get("enabled", current.enabled)),
            backup_dir=str(payload.get("backup_dir", current.backup_dir) or current.backup_dir),
            keep_count=int(keep),
            interval_hours=float(interval),
        )
        saved = auto_backup.save_settings(updated)
        removed = auto_backup.cleanup_old_backups(saved.keep_count, saved.backup_dir)
        return jsonify({"success": True, "settings": saved.__dict__, "removed": removed})
    except (TypeError, ValueError, OSError) as exc:
        return jsonify({"success": False, "message": str(exc)}), 400


@app.route("/api/backup/run", methods=["POST"])
def api_backup_run():
    try:
        result = auto_backup.create_backup(prefix="Telefonbuch_Backup", cleanup=True)
        return jsonify(result)
    except Exception as exc:  # noqa: BLE001
        return jsonify({"success": False, "message": str(exc)}), 500


@app.route("/create_backup")
def create_backup():
    try:
        result = auto_backup.create_backup(prefix="Telefonbuch_Backup", cleanup=True)
        return send_file(result["path"], as_attachment=True, download_name=result["name"])
    except Exception as e:
        return jsonify({"success": False, "message": str(e)})


@app.route("/restore_backup", methods=["POST"])
def restore_backup():
    if "backup_file" not in request.files:
        return jsonify({"success": False, "message": "Keine Datei ausgewählt"})

    file = request.files["backup_file"]
    if file.filename == "":
        return jsonify({"success": False, "message": "Keine Datei ausgewählt"})

    if file and file.filename.endswith(".db"):
        try:
            db_path = auto_backup.database_path()
            backup_current = None
            if db_path.is_file():
                result = auto_backup.create_backup(prefix="Telefonbuch_Backup", cleanup=True)
                backup_current = result.get("name")

            secure_filename(file.filename or "restore.db")
            temp_path = os.path.join("temp_restore.db")
            file.save(temp_path)

            try:
                test_conn = sqlite3.connect(temp_path)
                test_cursor = test_conn.cursor()
                test_cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='doctors'")
                if not test_cursor.fetchone():
                    test_conn.close()
                    os.remove(temp_path)
                    return jsonify(
                        {"success": False, "message": "Ungültige Backup-Datei: Keine doctors-Tabelle gefunden"}
                    )
                test_conn.close()
            except sqlite3.Error:
                if os.path.exists(temp_path):
                    os.remove(temp_path)
                return jsonify({"success": False, "message": "Ungültige SQLite-Datei"})

            shutil.move(temp_path, str(db_path))
            init_db()
            reload_fachrichtungen_from_db()

            msg = "Datenbank erfolgreich wiederhergestellt."
            if backup_current:
                msg += f" Backup der alten Version: {backup_current}"
            return jsonify({"success": True, "message": msg})

        except Exception as e:
            return jsonify({"success": False, "message": f"Fehler beim Wiederherstellen: {str(e)}"})
    else:
        return jsonify({"success": False, "message": "Nur .db Dateien sind erlaubt"})


def reload_fachrichtungen_from_db():
    """Lädt die Kategorien aus der Datenbank neu."""
    global STANDARD_FACHRICHTUNGEN
    STANDARD_FACHRICHTUNGEN = category_names()


@app.route("/reset_database", methods=["POST"])
def reset_database():
    """
    Setzt die Datenbank (Kontakte & Kategorien) komplett zurück und füllt sie
    mit den Standard-Kategorien + Beispielkontakten neu.

    Sicherheitsmechanismus: POST JSON {"confirm": "ja"}
    Optional: ?backup=0 um Backup zu unterdrücken (Standard: Backup wird erstellt).
    """
    try:
        payload = request.get_json(force=True, silent=True) or {}
    except Exception:
        payload = {}
    if (payload.get("confirm") or "").lower() != "ja":
        return jsonify({"success": False, "message": 'Bestätigung fehlt: JSON {"confirm": "ja"} senden.'}), 400

    backup_name = None
    db_path = auto_backup.database_path()
    if db_path.is_file() and request.args.get("backup", "1") != "0":
        try:
            backup_name = auto_backup.create_backup(prefix="Telefonbuch_Backup", cleanup=True).get("name")
        except Exception as exc:  # noqa: BLE001
            return jsonify({"success": False, "message": f"Backup vor Reset fehlgeschlagen: {exc}"}), 500

    # Tabellen leeren & neu befüllen
    conn = connect_db()
    cursor = conn.cursor()
    # Sicherstellen dass Schema existiert
    cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='doctors'")
    if not cursor.fetchone():
        conn.close()
        init_db()  # erstellt Schema + seed falls leer
        return jsonify({"success": True, "message": "Datenbank war leer – Schema initialisiert."})

    ensure_contact_columns(cursor)

    cursor.execute("DELETE FROM doctors")
    cursor.execute("DELETE FROM fachrichtungen")
    ensure_category_schema(cursor)
    seed_categories(cursor)
    insert_sample_contacts(cursor)
    conn.commit()
    conn.close()
    reload_fachrichtungen_from_db()

    return jsonify({"success": True, "message": "Datenbank zurückgesetzt und neu befüllt", "backup": backup_name})


if __name__ == "__main__":
    init_db()
    auto_backup.start_scheduler()
    print("Telefonbuch startet...")
    print(f"Web: http://localhost:{config.PORT}")
    print(f"Version {config.APP_VERSION} ({config.RELEASE_DATE})")
    if config.HOST == "127.0.0.1":
        print("Lokaler HTTP-Modus")
    else:
        print(f"Netzwerk-HTTP: http://[IP-ADRESSE]:{config.PORT}")
    ldap_on = bool(getattr(config, "LDAP_ENABLED", True))
    if ldap_on:
        start_ldap_server()
        status = {}
        for _ in range(25):
            time.sleep(0.1)
            status = ldap_status()
            if status.get("running") or status.get("error"):
                break
        if status.get("running"):
            print(f"LDAP: ldap://0.0.0.0:{status.get('port')}  (Status: /directory)")
        else:
            print(f"LDAP nicht gestartet: {status.get('error') or 'unbekannt'}")
    app.run(
        host=config.HOST,
        port=config.PORT,
        debug=config.DEBUG,
        use_reloader=False if ldap_on else config.DEBUG,
    )
