"""vCard 3.0 export for Telefonbuch contacts."""

from __future__ import annotations

from collections.abc import Iterable
from typing import Any

from contacts import facsimile_number


def _escape(value: str) -> str:
    return (
        str(value or "")
        .replace("\\", "\\\\")
        .replace(";", "\\;")
        .replace(",", "\\,")
        .replace("\r\n", "\\n")
        .replace("\n", "\\n")
    )


def _fold(line: str) -> str:
    if len(line) <= 75:
        return line
    chunks = [line[:75]]
    rest = line[75:]
    while rest:
        chunks.append(" " + rest[:74])
        rest = rest[74:]
    return "\r\n".join(chunks)


def contact_to_vcard(contact: dict[str, Any]) -> str:
    name = (contact.get("name") or "").strip() or "Unbenannt"
    lines = [
        "BEGIN:VCARD",
        "VERSION:3.0",
        f"UID:telefonbuch-{contact.get('id')}",
        f"FN:{_escape(name)}",
        f"N:{_escape(name)};;;;",
    ]
    category = (contact.get("fachrichtung") or "").strip()
    if category:
        lines.append(f"CATEGORIES:{_escape(category)}")
        lines.append(f"ORG:{_escape(contact.get('betriebsstaette') or name)};{_escape(category)}")
    elif contact.get("betriebsstaette"):
        lines.append(f"ORG:{_escape(contact['betriebsstaette'])}")
    telefon = (contact.get("telefon") or "").strip()
    fax = (contact.get("fax") or "").strip()
    if telefon:
        lines.append(f"TEL;TYPE=VOICE,WORK:{_escape(telefon)}")
    if fax:
        lines.append(f"TEL;TYPE=FAX,WORK:{_escape(fax)}")
    elif facsimile_number(contact) and facsimile_number(contact) != telefon or not fax and facsimile_number(contact):
        lines.append(f"TEL;TYPE=FAX,WORK:{_escape(facsimile_number(contact))}")
    email = (contact.get("email") or "").strip()
    if email:
        lines.append(f"EMAIL;TYPE=INTERNET:{_escape(email)}")
    adresse = (contact.get("adresse") or "").strip()
    if adresse:
        lines.append(f"ADR;TYPE=WORK:;;{_escape(adresse)};;;")
    note = (contact.get("bsnr") or "").strip()
    if note:
        lines.append(f"NOTE:{_escape(note)}")
    lines.append("END:VCARD")
    return "\r\n".join(_fold(line) for line in lines) + "\r\n"


def contacts_to_vcf(contacts: Iterable[dict[str, Any]]) -> str:
    return "".join(contact_to_vcard(contact) for contact in contacts)
