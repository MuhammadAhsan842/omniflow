#!/usr/bin/env python3
"""
Run Ridgeline Construction scenario (Twenty truth layer + Mailpit validation layer).

Prerequisites (same as TechVentures):
  - Mailpit: from backend/: docker compose --profile techventures up -d mailpit
  - Optional Twenty: backend/infra/twenty — set TWENTY_SERVER_URL + TWENTY_API_KEY in backend/.env

Usage (from backend/):
  PYTHONPATH=src python scripts/run_ridgeline_twenty_mailpit.py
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
    from src.integrations.ridgeline_construction_scenario import run_ridgeline_lifecycle

    r = await run_ridgeline_lifecycle()
    print(
        json.dumps(
            {
                "success": r.success,
                "phase1": r.phase1,
                "phase2": r.phase2,
                "phase3": r.phase3,
                "phase4": r.phase4,
            },
            indent=2,
            default=str,
        )
    )
    if not r.success:
        sys.exit(1)


if __name__ == "__main__":
    asyncio.run(_main())
