"""Live SQLite-backed LDAP server (ldaptor) for Ricoh and LAN-Fax."""

from __future__ import annotations

import threading
from typing import Any

import config
from contacts import list_contacts
from ldap_directory import (
    _values,
    contact_attributes,
    ldap_base_dn,
    ldap_bind_dn,
    ldap_bind_password,
    ldap_contacts_dn,
)

_state: dict[str, Any] = {
    "running": False,
    "port": None,
    "error": "",
    "thread": None,
}
_lock = threading.Lock()


def ldap_status() -> dict[str, Any]:
    with _lock:
        return dict(_state)


def _set_state(**kwargs: Any) -> None:
    with _lock:
        _state.update(kwargs)


def _as_text(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, bytes):
        return value.decode("utf-8", "replace")
    return str(value)


def build_ldap_root():
    from ldaptor.inmemory import ReadOnlyInMemoryLDAPEntry

    contacts_dn = ldap_contacts_dn()
    bind_dn = ldap_bind_dn()
    base_dn = ldap_base_dn()
    # Tree: dc=lan → dc=telefonbuch,dc=lan → ou=contacts + cn=readonly
    root = ReadOnlyInMemoryLDAPEntry(
        "dc=lan",
        {
            "objectClass": [b"top", b"dcObject", b"organization"],
            "dc": _values("lan"),
            "o": _values("Telefonbuch"),
        },
    )
    org = root.addChild(
        "dc=telefonbuch",
        {
            "objectClass": [b"top", b"dcObject", b"organization"],
            "dc": _values("telefonbuch"),
            "o": _values("Telefonbuch"),
        },
    )
    bind_rdn = bind_dn.split(",", 1)[0]
    org.addChild(
        bind_rdn,
        {
            "objectClass": [b"top", b"simpleSecurityObject", b"organizationalRole"],
            "cn": _values("readonly"),
            "userPassword": _values(ldap_bind_password()),
            "description": _values("Ricoh / LAN-Fax read-only bind"),
        },
    )
    contacts_rdn = contacts_dn.split(",", 1)[0]
    ou = org.addChild(
        contacts_rdn,
        {
            "objectClass": [b"top", b"organizationalUnit"],
            "ou": _values("contacts"),
            "description": _values("Telefonbuch contacts"),
        },
    )
    for contact in list_contacts():
        ou.addChild(f"uid=c{contact['id']}", contact_attributes(contact))
    # Sanity: requested base DN should live under this tree
    del base_dn
    return root


def _make_protocol(factory_cls):
    from ldaptor.protocols import pureldap
    from ldaptor.protocols.ldap import ldaperrors, ldapserver
    from twisted.internet import defer

    class LiveLDAPServer(ldapserver.LDAPServer):
        def handle_LDAPBindRequest(self, request, controls, reply):
            self.factory.refresh_root()
            version = int(getattr(request, "version", 3) or 3)
            if version not in (2, 3):
                raise ldaperrors.LDAPProtocolError(f"LDAP version {version} not supported")
            self.checkControls(controls)
            dn = _as_text(getattr(request, "dn", "")).strip()
            password = _as_text(getattr(request, "auth", ""))
            if not dn:
                self.boundUser = None
                return defer.succeed(pureldap.LDAPBindResponse(resultCode=0))
            expected_dn = ldap_bind_dn()
            if dn.lower() == expected_dn.lower() and password == ldap_bind_password():
                self.boundUser = expected_dn
                return defer.succeed(pureldap.LDAPBindResponse(resultCode=0))
            return ldapserver.LDAPServer.handle_LDAPBindRequest(self, request, controls, reply)

        def handle_LDAPSearchRequest(self, request, controls, reply):
            self.factory.refresh_root()
            return ldapserver.LDAPServer.handle_LDAPSearchRequest(self, request, controls, reply)

    factory_cls.protocol = LiveLDAPServer
    return factory_cls


def _usable_port(host: str, port: int) -> bool:
    import socket

    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        sock.bind((host, port))
        return True
    except OSError:
        return False
    finally:
        sock.close()


def _choose_port(host: str, preferred: int, fallback: int) -> int:
    if _usable_port(host, preferred):
        return preferred
    if fallback and fallback != preferred and _usable_port(host, fallback):
        print(f"LDAP-Port {preferred} nicht nutzbar — Fallback {fallback}")
        return fallback
    raise PermissionError(f"LDAP-Ports {preferred}/{fallback} nicht bindbar")


def _run_reactor(host: str, preferred_port: int, fallback_port: int) -> None:
    from ldaptor.interfaces import IConnectedLDAPEntry
    from twisted.internet import reactor
    from twisted.internet.protocol import ServerFactory
    from twisted.python.components import registerAdapter

    class LDAPServerFactory(ServerFactory):
        protocol = None

        def __init__(self) -> None:
            self.debug = bool(getattr(config, "DEBUG", False))
            self.root = build_ldap_root()

        def refresh_root(self) -> None:
            self.root = build_ldap_root()

    _make_protocol(LDAPServerFactory)
    factory = LDAPServerFactory()
    registerAdapter(lambda x: x.root, LDAPServerFactory, IConnectedLDAPEntry)
    try:
        port = _choose_port(host, preferred_port, fallback_port)
        reactor.listenTCP(port, factory, interface=host)  # type: ignore[arg-type]
        _set_state(running=True, port=port, error="")
        print(f"LDAP-Verzeichnis: ldap://{host or '0.0.0.0'}:{port}")
    except Exception as exc:
        _set_state(running=False, port=None, error=str(exc))
        print(f"LDAP-Server konnte nicht starten: {exc}")
        return
    reactor.run(installSignalHandlers=False)  # type: ignore[call-arg,misc]


def start_ldap_server() -> None:
    if not getattr(config, "LDAP_ENABLED", True):
        _set_state(running=False, port=None, error="LDAP deaktiviert")
        return
    with _lock:
        if _state.get("thread") and _state["thread"].is_alive():
            return
    host = getattr(config, "LDAP_HOST", "0.0.0.0")
    port = int(getattr(config, "LDAP_PORT", 389))
    fallback = int(getattr(config, "LDAP_FALLBACK_PORT", 3389))
    thread = threading.Thread(
        target=_run_reactor,
        args=(host, port, fallback),
        name="telefonbuch-ldap",
        daemon=True,
    )
    _set_state(thread=thread, error="")
    thread.start()
