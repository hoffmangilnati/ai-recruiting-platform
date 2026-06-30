#!/bin/sh
# Railway start command for the frontend service (SPEC 19). Injects this
# environment's backend URL into env.js, then serves the static files.
set -e
: "${BACKEND_PUBLIC_URL:?BACKEND_PUBLIC_URL must be set}"
case "$BACKEND_PUBLIC_URL" in
  *'"'*|*'<'*|*'>'*)
    echo "BACKEND_PUBLIC_URL must not contain quotes or angle brackets" >&2
    exit 1
    ;;
esac
echo "window.__API_BASE__ = \"${BACKEND_PUBLIC_URL}\";" > env.js
exec python3 -m http.server "${PORT:-8080}"
