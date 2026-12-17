#!/bin/bash
# Installiert ein Telefonbuch-*.deb (ohne Dienst-Neustart — macht die App danach selbst).
# Aufruf: sudo -n /usr/lib/telefonbuch/apply-update.sh /pfad/zum.deb
set -euo pipefail
DEB="${1:-}"
if [[ -z "$DEB" || ! -f "$DEB" ]]; then
  echo "Usage: $0 /path/to/Telefonbuch-VERSION-amd64.deb" >&2
  exit 2
fi
case "$(basename "$DEB")" in
  Telefonbuch-*.deb|telefonbuch_*.deb) ;;
  *)
    echo "Nur Telefonbuch-*.deb erlaubt." >&2
    exit 2
    ;;
esac

# Für apt lesbar machen (falls Cache nur für telefonbuch)
install -m 644 -o root -g root "$DEB" /var/cache/telefonbuch/updates/.incoming.deb
DEB_INSTALL=/var/cache/telefonbuch/updates/.incoming.deb

export DEBIAN_FRONTEND=noninteractive
if command -v apt-get >/dev/null 2>&1; then
  apt-get install -y --reinstall "$DEB_INSTALL" || dpkg -i "$DEB_INSTALL"
else
  dpkg -i "$DEB_INSTALL"
fi
rm -f "$DEB_INSTALL"
systemctl daemon-reload || true
# Sicherstellen, dass der Dienst nach dem Paket-Upgrade wieder läuft
# (falls prerm/systemd den alten Prozess beendet hat).
systemctl start telefonbuch.service || systemctl restart telefonbuch.service || true
echo "Telefonbuch-Paket installiert."
