#!/usr/bin/env bash
# Baut Telefonbuch-${VERSION}-amd64.deb unter dist/
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
VERSION="$(tr -d '[:space:]' < "$ROOT/VERSION")"
if [[ ! "$VERSION" =~ ^[0-9]+\.[0-9]+\.[0-9]+$ ]]; then
  echo "Ungültige VERSION: $VERSION" >&2
  exit 1
fi

STAGE="$ROOT/dist/.deb-staging"
rm -rf "$STAGE"
mkdir -p "$STAGE"
trap 'rm -rf "$STAGE"' EXIT

PKG_ROOT="$STAGE/telefonbuch"
mkdir -p "$PKG_ROOT"

cp -a "$ROOT/packaging/deb/DEBIAN" "$PKG_ROOT/"
cp -a "$ROOT/packaging/deb/lib" "$PKG_ROOT/"
cp -a "$ROOT/packaging/deb/usr" "$PKG_ROOT/"
cp -a "$ROOT/packaging/deb/etc" "$PKG_ROOT/"

sed -i "s/__VERSION__/${VERSION}/g" "$PKG_ROOT/DEBIAN/control"
sed -i "s/__VERSION__/${VERSION}/g" "$PKG_ROOT/DEBIAN/postinst"

chmod 755 "$PKG_ROOT/DEBIAN/postinst" "$PKG_ROOT/DEBIAN/prerm" "$PKG_ROOT/DEBIAN/postrm"
chmod 755 "$PKG_ROOT/usr/lib/telefonbuch/apply-update.sh"
chmod 440 "$PKG_ROOT/etc/sudoers.d/telefonbuch"

OPT="$PKG_ROOT/opt/telefonbuch"
mkdir -p "$OPT"
for item in \
  app.py categories.py contacts.py config.py system_update.py github_deb_updates.py \
  auto_backup.py ldap_directory.py ldap_server.py vcard.py \
  requirements.txt VERSION README.md \
  templates static deploy; do
  if [[ -e "$ROOT/$item" ]]; then
    cp -a "$ROOT/$item" "$OPT/"
  fi
done

find "$OPT" -type d -name '__pycache__' -exec rm -rf {} + 2>/dev/null || true
find "$OPT" -type d -name '.mypy_cache' -exec rm -rf {} + 2>/dev/null || true

# CRLF aus Shell-Skripten entfernen
find "$OPT" -name '*.sh' -exec sed -i 's/\r$//' {} +

mkdir -p "$ROOT/dist"
OUT="$ROOT/dist/Telefonbuch-${VERSION}-amd64.deb"
rm -f "$OUT"
dpkg-deb --root-owner-group --build "$PKG_ROOT" "$OUT"
echo "Built: $OUT"
ls -lh "$OUT"
