"""Shared contact access for the web UI, LDAP directory, and vCard export."""

from __future__ import annotations

import re
import sqlite3
from collections.abc import Sequence
from typing import Any

import config

CONTACT_FIELDS = (
    "id",
    "name",
    "fachrichtung",
    "bsnr",
    "betriebsstaette",
    "adresse",
    "telefon",
    "fax",
    "email",
    "typ",
)
CONTACT_SELECT = ", ".join(CONTACT_FIELDS)

SAMPLE_CONTACTS = [
    (
        "IT Service Müller",
        "IT-Support",
        "HINW-0001",
        "Zentrale",
        "Technikweg 5, 12345 Musterstadt",
        "030-111111",
        "030-111111",
        "",
        "sonstiges",
    ),
    (
        "Hausmeister König",
        "Hausmeisterservice",
        "HINW-0002",
        "Objektbetreuung",
        "Serviceallee 7, 12345 Musterstadt",
        "030-222222",
        "030-222222",
        "",
        "sonstiges",
    ),
    (
        "Fensterputzer Klarblick",
        "Fensterreinigung",
        "HINW-0003",
        "Team Nord",
        "Glasweg 9, 12345 Musterstadt",
        "030-333333",
        "030-333333",
        "",
        "sonstiges",
    ),
    (
        "Taxi Schnell",
        "Taxi",
        "HINW-0004",
        "Fahrdienst",
        "Bahnhofstraße 12, 12345 Musterstadt",
        "030-444444",
        "030-444444",
        "",
        "sonstiges",
    ),
    (
        "Blumen & Garten Fehn",
        "Gartenpflege",
        "HINW-0005",
        "Gärtnerei",
        "Grünweg 3, 12345 Musterstadt",
        "030-555555",
        "030-555555",
        "",
        "sonstiges",
    ),
    (
        "Praxis Dr. Beispiel",
        "Urologie",
        "123456789",
        "Praxis",
        "Klinikweg 1, 12345 Musterstadt",
        "030-999999",
        "",
        "",
        "arzt",
    ),
]


def database_path() -> str:
    return getattr(config, "DATABASE_NAME", "bsnr_database.db")


def connect_db() -> sqlite3.Connection:
    conn = sqlite3.connect(database_path())
    cursor = conn.cursor()
    cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='doctors'")
    if cursor.fetchone():
        ensure_contact_columns(cursor)
        from categories import ensure_category_schema

        ensure_category_schema(cursor)
        migrate_arzt_types(cursor)
        conn.commit()
    return conn


def ensure_contact_columns(cursor: sqlite3.Cursor) -> None:
    cursor.execute("PRAGMA table_info(doctors)")
    columns = {column[1] for column in cursor.fetchall()}
    if "adresse" not in columns:
        cursor.execute("ALTER TABLE doctors ADD COLUMN adresse TEXT")
    if "telefon" not in columns:
        cursor.execute("ALTER TABLE doctors ADD COLUMN telefon TEXT")
    if "fax" not in columns:
        cursor.execute("ALTER TABLE doctors ADD COLUMN fax TEXT")
    if "email" not in columns:
        cursor.execute("ALTER TABLE doctors ADD COLUMN email TEXT")
    if "typ" not in columns:
        cursor.execute("ALTER TABLE doctors ADD COLUMN typ TEXT NOT NULL DEFAULT 'sonstiges'")


def hint_display(value: str | None) -> str:
    text = value or ""
    if text.startswith("HINW-AUTO-"):
        return ""
    return text


def looks_like_bsnr(value: str | None) -> bool:
    digits = re.sub(r"\D+", "", value or "")
    return len(digits) == 9


def migrate_arzt_types(cursor: sqlite3.Cursor) -> None:
    arzt_cats: set[str] = set()
    try:
        cursor.execute("SELECT LOWER(name) FROM fachrichtungen WHERE kind = 'arzt'")
        arzt_cats = {(row[0] or "") for row in cursor.fetchall()}
    except sqlite3.OperationalError:
        arzt_cats = set()
    cursor.execute("SELECT id, bsnr, typ, fachrichtung FROM doctors")
    for contact_id, bsnr, typ, fachrichtung in cursor.fetchall():
        if (typ or "sonstiges") == "arzt":
            continue
        if looks_like_bsnr(bsnr) or (fachrichtung or "").casefold() in arzt_cats:
            cursor.execute("UPDATE doctors SET typ = 'arzt' WHERE id = ?", (contact_id,))


def is_arzt(contact: dict[str, Any]) -> bool:
    if (contact.get("typ") or "").strip().lower() == "arzt":
        return True
    return looks_like_bsnr(contact.get("bsnr") or "")


def copy_target(contact: dict[str, Any]) -> tuple[str, str]:
    if is_arzt(contact):
        return (contact.get("bsnr") or "").strip(), "BSNR"
    return (contact.get("telefon") or "").strip(), "Telefonnummer"


def contact_from_row(row: Sequence[Any], *, hide_auto_hint: bool = True) -> dict[str, Any]:
    payload = {
        "id": row[0],
        "name": row[1] or "",
        "fachrichtung": row[2] or "",
        "bsnr": row[3] or "",
        "betriebsstaette": row[4] or "",
        "adresse": row[5] or "",
        "telefon": row[6] or "",
        "fax": (row[7] or "") if len(row) > 7 else "",
        "email": (row[8] or "") if len(row) > 8 else "",
        "typ": (row[9] or "sonstiges") if len(row) > 9 else "sonstiges",
    }
    if hide_auto_hint and not is_arzt(payload):
        payload["bsnr"] = hint_display(payload["bsnr"])
    payload["is_arzt"] = is_arzt(payload)
    copy_value, copy_label = copy_target(payload)
    payload["copy_value"] = copy_value
    payload["copy_label"] = copy_label
    return payload


def manage_tuple(contact: dict[str, Any]) -> tuple[Any, ...]:
    return (
        contact["id"],
        contact["name"],
        contact["fachrichtung"],
        contact["bsnr"],
        contact["betriebsstaette"],
        contact["adresse"],
        contact["telefon"],
        contact["fax"],
        contact["email"],
        contact.get("typ") or "sonstiges",
    )


def list_contacts(*, hide_auto_hint: bool = True) -> list[dict[str, Any]]:
    conn = connect_db()
    try:
        cursor = conn.cursor()
        cursor.execute(f"SELECT {CONTACT_SELECT} FROM doctors ORDER BY name")
        return [contact_from_row(row, hide_auto_hint=hide_auto_hint) for row in cursor.fetchall()]
    finally:
        conn.close()


def get_contact(contact_id: int, *, hide_auto_hint: bool = True) -> dict[str, Any] | None:
    conn = connect_db()
    try:
        cursor = conn.cursor()
        cursor.execute(f"SELECT {CONTACT_SELECT} FROM doctors WHERE id = ?", (contact_id,))
        row = cursor.fetchone()
        if row is None:
            return None
        return contact_from_row(row, hide_auto_hint=hide_auto_hint)
    finally:
        conn.close()


def facsimile_number(contact: dict[str, Any]) -> str:
    """Ricoh fax attribute: dedicated fax, otherwise telephone."""
    return (contact.get("fax") or contact.get("telefon") or "").strip()


def insert_sample_contacts(cursor: sqlite3.Cursor) -> None:
    cursor.executemany(
        """
        INSERT INTO doctors (name, fachrichtung, bsnr, betriebsstaette, adresse, telefon, fax, email, typ)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        SAMPLE_CONTACTS,
    )


def create_doctors_table(cursor: sqlite3.Cursor) -> None:
    cursor.execute(
        """
        CREATE TABLE doctors (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            fachrichtung TEXT NOT NULL,
            bsnr TEXT UNIQUE NOT NULL,
            betriebsstaette TEXT,
            adresse TEXT,
            telefon TEXT,
            fax TEXT,
            email TEXT,
            typ TEXT NOT NULL DEFAULT 'sonstiges',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
        """
    )


def contact_values(data: dict[str, Any]) -> tuple[str, ...]:
    return (
        data.get("name") or "",
        data.get("fachrichtung") or "",
        data.get("bsnr") or "",
        data.get("betriebsstaette") or "",
        data.get("adresse") or "",
        data.get("telefon") or "",
        data.get("fax") or "",
        data.get("email") or "",
        data.get("typ") or "sonstiges",
    )
