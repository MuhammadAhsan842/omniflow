#!/usr/bin/env bash
# Create .env for Twenty stack with a random APP_SECRET if missing.
set -euo pipefail
cd "$(dirname "$0")"
if [[ ! -f .env ]]; then
  cp .env.example .env
  python3 <<'PY'
import pathlib
import secrets

p = pathlib.Path(".env")
lines = p.read_text().splitlines()
sec = secrets.token_urlsafe(32)
out = []
for line in lines:
    if line.startswith("APP_SECRET="):
        out.append(f"APP_SECRET={sec}")
    else:
        out.append(line)
p.write_text("\n".join(out) + "\n")
PY
  echo "Created .env with random APP_SECRET. Edit PG_DATABASE_PASSWORD if needed."
else
  echo ".env already exists — not overwriting."
fi
