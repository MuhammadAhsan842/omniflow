#!/usr/bin/env python3
"""
Run TechVentures Ltd lifecycle scenario (Twenty truth layer + Mailpit validation layer).

Prerequisites:
  - pip install httpx  (Mailpit REST assertions; listed in requirements.txt)
  - Mailpit: docker compose --profile techventures up -d mailpit
    (SMTP :1025, UI/API :8025). If Docker uses a non-default socket:
    DOCKER_HOST=unix:///var/run/docker.sock docker compose --profile techventures up -d mailpit
  - Optional Twenty: backend/infra/twenty (see SETUP.txt) — docker compose + API keys.
    Set TWENTY_SERVER_URL + TWENTY_API_KEY in backend/.env for live CRM phases.

Usage (from backend/):
  PYTHONPATH=src python scripts/run_techventures_twenty_mailpit.py
"""

from __future__ import annotations

import asyncio
import json
import os
import sys


def _prepend() -> None:
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    if root not in sys.path:
        sys.path.insert(0, root)


async def _main() -> None:
    _prepend()
    from src.integrations.techventures_scenario import run_techventures_lifecycle

    r = await run_techventures_lifecycle()
    print(json.dumps({"success": r.success, "phase1": r.phase1, "phase2": r.phase2, "phase3": r.phase3, "phase4": r.phase4}, indent=2, default=str))
    if not r.success:
        sys.exit(1)


if __name__ == "__main__":
    asyncio.run(_main())
