"""Map SQLite contacts to a Ricoh-friendly inetOrgPerson LDAP tree."""

from __future__ import annotations

import socket
from typing import Any

import config
from contacts import facsimile_number, list_contacts

DEFAULT_BASE_DN = "dc=telefonbuch,dc=lan"
DEFAULT_CONTACTS_OU = "ou=contacts,dc=telefonbuch,dc=lan"
DEFAULT_BIND_DN = "cn=readonly,dc=telefonbuch,dc=lan"


def ldap_base_dn() -> str:
    return getattr(config, "LDAP_BASE_DN", DEFAULT_BASE_DN)


def ldap_contacts_dn() -> str:
    return getattr(config, "LDAP_CONTACTS_DN", DEFAULT_CONTACTS_OU)


def ldap_bind_dn() -> str:
    return getattr(config, "LDAP_BIND_DN", DEFAULT_BIND_DN)


def ldap_bind_password() -> str:
    return getattr(config, "LDAP_BIND_PASSWORD", "telefonbuch")


def lan_ipv4() -> str:
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        sock.connect(("1.1.1.1", 80))
        return sock.getsockname()[0]
    except OSError:
        return "127.0.0.1"
    finally:
        sock.close()


def _values(*parts: str) -> list[bytes]:
    encoded: list[bytes] = []
    for part in parts:
        text = str(part or "").strip()
        if text:
            encoded.append(text.encode("utf-8"))
    return encoded


def surname_from_name(name: str) -> str:
    parts = [part for part in (name or "").replace(",", " ").split() if part]
    return parts[-1] if parts else "Kontakt"


def contact_dn(contact: dict[str, Any], contacts_dn: str | None = None) -> str:
    return f"uid=c{contact['id']},{contacts_dn or ldap_contacts_dn()}"


def contact_attributes(contact: dict[str, Any]) -> dict[str, list[bytes]]:
    name = (contact.get("name") or "").strip() or "Unbenannt"
    attrs: dict[str, list[bytes]] = {
        "objectClass": [b"top", b"person", b"organizationalPerson", b"inetOrgPerson"],
        "uid": _values(f"c{contact['id']}"),
        "cn": _values(name),
        "sn": _values(surname_from_name(name)),
        "displayName": _values(name),
    }
    given = name.rsplit(" ", 1)[0].strip() if " " in name else ""
    if given and given != name:
        attrs["givenName"] = _values(given)
    category = (contact.get("fachrichtung") or "").strip()
    if category:
        attrs["ou"] = _values(category)
    org = (contact.get("betriebsstaette") or "").strip() or name
    attrs["o"] = _values(org)
    telefon = (contact.get("telefon") or "").strip()
    if telefon:
        attrs["telephoneNumber"] = _values(telefon)
    fax = facsimile_number(contact)
    if fax:
        attrs["facsimileTelephoneNumber"] = _values(fax)
    email = (contact.get("email") or "").strip()
    if email:
        attrs["mail"] = _values(email)
    adresse = (contact.get("adresse") or "").strip()
    if adresse:
        attrs["postalAddress"] = _values(adresse)
        attrs["street"] = _values(adresse)
    note = (contact.get("bsnr") or "").strip()
    if note:
        attrs["description"] = _values(note)
    return attrs


def directory_settings(bound_port: int | None = None, ldap_error: str | None = None) -> dict[str, Any]:
    host = lan_ipv4()
    http_port = int(getattr(config, "PORT", 5001))
    ldap_port = int(bound_port or getattr(config, "LDAP_PORT", 389))
    return {
        "http_host": host,
        "http_port": http_port,
        "http_url": f"http://{host}:{http_port}",
        "vcard_url": f"http://{host}:{http_port}/export/contacts.vcf",
        "ldap_enabled": bool(getattr(config, "LDAP_ENABLED", True)),
        "ldap_host": host,
        "ldap_port": ldap_port,
        "ldap_url": f"ldap://{host}:{ldap_port}",
        "base_dn": ldap_base_dn(),
        "contacts_dn": ldap_contacts_dn(),
        "bind_dn": ldap_bind_dn(),
        "bind_password": ldap_bind_password(),
        "name_attr": "cn",
        "mail_attr": "mail",
        "fax_attr": "facsimileTelephoneNumber",
        "company_attr": "o",
        "department_attr": "ou",
        "contact_count": len(list_contacts()),
        "ldap_error": ldap_error or "",
    }
