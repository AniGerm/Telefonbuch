#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"

export TELEFONBUCH_HOST="${TELEFONBUCH_HOST:-0.0.0.0}"
export TELEFONBUCH_LDAP_ENABLED="${TELEFONBUCH_LDAP_ENABLED:-1}"

if [[ -x venv/bin/python ]]; then
  PYTHON=venv/bin/python
else
  PYTHON=python3
fi

echo "Telefonbuch Netzwerk-Server"
echo "HTTP:  http://0.0.0.0:${TELEFONBUCH_PORT:-5001}"
echo "LDAP:  Port ${TELEFONBUCH_LDAP_PORT:-389} (Fallback ${TELEFONBUCH_LDAP_FALLBACK_PORT:-3389})"
echo "Status: http://127.0.0.1:${TELEFONBUCH_PORT:-5001}/directory"
echo
exec "$PYTHON" app.py
