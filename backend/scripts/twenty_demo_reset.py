#!/usr/bin/env python3
"""Arm the GrowthFlow → Twenty CRM sync demo.

Deletes the 8 Meridian Health Plan provider-practice companies from Twenty so
the next "Sync to Twenty CRM" click in the demo creates them fresh — a clean
"watch the data move" moment. Safe to run repeatedly (before each rehearsal).

Run from the backend/ directory:
    python scripts/twenty_demo_reset.py
"""
from __future__ import annotations

import asyncio
import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parent.parent
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from src.integrations.twenty_client import TwentyRestClient  # noqa: E402

# The provider practices GrowthFlow syncs (lower-cased for matching).
PRACTICES = {
    "hartford cardiology associates",
    "coastal orthopedics group",
    "new haven primary care network",
    "meridian behavioral health partners",
    "statewide oncology specialists",
    "valley imaging & radiology",
    "eastside pediatrics",
    "lakeshore nephrology",
}


def _rows(payload) -> list:
    if isinstance(payload, list):
        return payload
    if isinstance(payload, dict):
        inner = payload.get("data")
        if isinstance(inner, dict) and inner.get("companies"):
            return inner["companies"]
        if payload.get("companies"):
            return payload["companies"]
    return []


async def main() -> int:
    client = TwentyRestClient()
    if not client.configured():
        print("Twenty CRM is not configured (TWENTY_SERVER_URL / TWENTY_API_KEY).", file=sys.stderr)
        return 1

    listing = await client.request("GET", f"{client.rest_prefix}/companies?limit=200")
    if not listing.get("ok"):
        print(f"Could not list Twenty companies: {listing.get('error') or listing.get('status_code')}", file=sys.stderr)
        return 1

    rows = _rows(listing.get("data") or {})
    targets = [
        r for r in rows
        if isinstance(r, dict) and (r.get("name") or "").strip().lower() in PRACTICES
    ]
    print(f"Found {len(targets)} demo practice(s) in Twenty CRM.")

    deleted = 0
    for r in targets:
        cid = r.get("id")
        if not cid:
            continue
        res = await client.request("DELETE", f"{client.rest_prefix}/companies/{cid}")
        if res.get("ok"):
            deleted += 1
            print(f"  removed: {r.get('name')}")
        else:
            print(f"  FAILED:  {r.get('name')} — HTTP {res.get('status_code')}")

    print(f"\nDone — {deleted} practice(s) removed from Twenty.")
    print("The GrowthFlow 'Sync to Twenty CRM' button is now armed for a fresh demo run.")
    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
