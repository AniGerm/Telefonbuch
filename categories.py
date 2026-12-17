"""Canonical category names from SQLite — Arzt-Fachrichtungen vs. sonstige Kontakte."""

from __future__ import annotations

import contextlib
import sqlite3

STANDARD_SONSTIGE = [
    "IT-Support",
    "Hausmeisterservice",
    "Fensterreinigung",
    "Elektriker",
    "Sanitär & Heizung",
    "Schlüsseldienst",
    "Gartenpflege",
    "Reinigungsservice",
    "Steuerberatung",
    "Rechtsanwalt",
    "Bäckerei",
    "Apotheke",
    "Supermarkt",
    "Kfz-Werkstatt",
    "Taxi",
    "Pflegedienst",
    "Malerbetrieb",
    "Tischlerei",
    "Umzugsservice",
    "Sicherheitsdienst",
    "Catering",
    "Eventplanung",
    "Fotografie",
    "Webdesign",
    "Marketingagentur",
    "Druckerei",
    "Schneiderei",
    "Physiotherapie",
    "Fitnessstudio",
    "Musikschule",
    "Fahrradverleih",
]

STANDARD_ARZT = [
    "Allgemeinmedizin",
    "Anästhesie",
    "Augenheilkunde",
    "Chirurgie",
    "Dermatologie",
    "Gynäkologie",
    "HNO",
    "Innere Medizin",
    "Kardiologie",
    "Neurologie",
    "Orthopädie",
    "Pädiatrie",
    "Psychiatrie",
    "Radiologie",
    "Unfallchirurgie",
    "Urologie",
]


def ensure_category_schema(cursor) -> None:
    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS fachrichtungen (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT UNIQUE NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
        """
    )
    cursor.execute("PRAGMA table_info(fachrichtungen)")
    columns = {column[1] for column in cursor.fetchall()}
    if "kind" not in columns:
        cursor.execute("ALTER TABLE fachrichtungen ADD COLUMN kind TEXT NOT NULL DEFAULT 'sonstiges'")
    merge_duplicate_categories(cursor)
    try:
        cursor.execute(
            "CREATE UNIQUE INDEX IF NOT EXISTS idx_fachrichtungen_name_nocase ON fachrichtungen (LOWER(name))"
        )
    except sqlite3.IntegrityError:
        merge_duplicate_categories(cursor)
        cursor.execute(
            "CREATE UNIQUE INDEX IF NOT EXISTS idx_fachrichtungen_name_nocase ON fachrichtungen (LOWER(name))"
        )


def seed_categories(cursor) -> None:
    for name in STANDARD_SONSTIGE:
        cursor.execute(
            "INSERT OR IGNORE INTO fachrichtungen (name, kind) VALUES (?, 'sonstiges')",
            (name,),
        )
    for name in STANDARD_ARZT:
        cursor.execute(
            "INSERT OR IGNORE INTO fachrichtungen (name, kind) VALUES (?, 'arzt')",
            (name,),
        )
    cursor.execute(
        """
        UPDATE fachrichtungen
        SET kind = 'arzt'
        WHERE kind = 'sonstiges'
          AND LOWER(name) IN ({})
        """.format(",".join("?" for _ in STANDARD_ARZT)),
        [name.lower() for name in STANDARD_ARZT],
    )
    canonicalize_stored_categories(cursor)


def list_categories(cursor=None) -> list[dict[str, str]]:
    from contacts import connect_db

    own = cursor is None
    conn = None
    if own:
        conn = connect_db()
        cursor = conn.cursor()
        ensure_category_schema(cursor)
    try:
        cursor.execute("SELECT name, kind FROM fachrichtungen ORDER BY CASE WHEN kind = 'arzt' THEN 0 ELSE 1 END, name")
        rows = [{"name": row[0], "kind": row[1] or "sonstiges"} for row in cursor.fetchall()]
        return rows
    finally:
        if own and conn is not None:
            conn.close()


def category_names(kind: str | None = None) -> list[str]:
    rows = list_categories()
    if kind:
        return [row["name"] for row in rows if row["kind"] == kind]
    return [row["name"] for row in rows]


def _folded(name: str | None) -> str:
    return " ".join((name or "").split()).casefold()


def merge_duplicate_categories(cursor) -> None:
    cursor.execute("SELECT id, name FROM fachrichtungen")
    grouped: dict[str, list[tuple[int, str]]] = {}
    for category_id, name in cursor.fetchall():
        grouped.setdefault(_folded(name), []).append((category_id, name or ""))
    for rows in grouped.values():
        if len(rows) < 2:
            continue
        _keep_id, keep_name = rows[0]
        for category_id, name in rows[1:]:
            with contextlib.suppress(sqlite3.OperationalError):
                cursor.execute(
                    "UPDATE doctors SET fachrichtung = ? WHERE LOWER(fachrichtung) = LOWER(?)",
                    (keep_name, name),
                )
            cursor.execute("DELETE FROM fachrichtungen WHERE id = ?", (category_id,))


def canonicalize_stored_categories(cursor) -> None:
    try:
        cursor.execute(
            "SELECT DISTINCT fachrichtung FROM doctors WHERE fachrichtung IS NOT NULL AND TRIM(fachrichtung) != ''"
        )
    except Exception:
        return
    for (name,) in cursor.fetchall():
        typed = " ".join((name or "").split())
        if not typed:
            continue
        cursor.execute("SELECT name FROM fachrichtungen WHERE LOWER(name) = LOWER(?)", (typed,))
        row = cursor.fetchone()
        canonical = row[0] if row else typed
        if not row:
            cursor.execute(
                "INSERT OR IGNORE INTO fachrichtungen (name, kind) VALUES (?, 'sonstiges')",
                (canonical,),
            )
        if name != canonical:
            cursor.execute("UPDATE doctors SET fachrichtung = ? WHERE fachrichtung = ?", (canonical, name))


def resolve_category(name: str, *, kind: str | None = None, create: bool = True) -> str:
    """Map typed text onto an existing category (case-insensitive)."""
    typed = " ".join((name or "").split())
    if not typed:
        raise ValueError("Kategorie fehlt")
    wanted_kind = "arzt" if kind == "arzt" else "sonstiges"
    from contacts import connect_db

    conn = connect_db()
    try:
        cursor = conn.cursor()
        ensure_category_schema(cursor)
        cursor.execute("SELECT name, kind FROM fachrichtungen")
        rows = cursor.fetchall()
        lower = _folded(typed)
        match = next((row for row in rows if _folded(row[0]) == lower), None)
        if match:
            exact_name, exact_kind = match[0], match[1] or "sonstiges"
            if kind == "arzt" and exact_kind != "arzt":
                cursor.execute("UPDATE fachrichtungen SET kind = 'arzt' WHERE name = ?", (exact_name,))
                conn.commit()
            return exact_name
        if not create:
            return typed
        try:
            cursor.execute(
                "INSERT INTO fachrichtungen (name, kind) VALUES (?, ?)",
                (typed, wanted_kind),
            )
            conn.commit()
            return typed
        except sqlite3.IntegrityError:
            conn.rollback()
            cursor.execute("SELECT name FROM fachrichtungen WHERE LOWER(name) = LOWER(?)", (typed,))
            existing = cursor.fetchone()
            if existing:
                return existing[0]
            raise
    finally:
        conn.close()
