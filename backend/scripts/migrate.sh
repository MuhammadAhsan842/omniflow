#!/usr/bin/env bash
# Apply all Alembic migrations (creates `workflows` and other Phase 2 tables at revision 002_phase2_modules).
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"
if [[ ! -f alembic.ini ]]; then
  echo "Run this script from the backend directory (expected alembic.ini in $ROOT)" >&2
  exit 1
fi
PY="${ROOT}/venv/bin/python"
if [[ ! -x "$PY" ]]; then
  PY="python3"
fi
echo "Applying migrations from $ROOT ..."
exec "$PY" -m alembic upgrade head
