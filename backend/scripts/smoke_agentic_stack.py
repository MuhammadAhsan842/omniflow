#!/usr/bin/env python3
"""Hit public agent + health endpoints (no auth). Run from repo: python backend/scripts/smoke_agentic_stack.py"""

from __future__ import annotations

import json
import sys
import urllib.error
import urllib.request

BASE = "http://127.0.0.1:8000"


def get(path: str) -> dict:
    req = urllib.request.Request(f"{BASE}{path}", method="GET")
    with urllib.request.urlopen(req, timeout=15) as resp:
        return json.loads(resp.read().decode("utf-8"))


def main() -> int:
    try:
        health = get("/health")
        system = get("/api/v1/system/status")
        status = get("/api/v1/agents/status")
        roadmap = get("/api/v1/agents/roadmap")
    except urllib.error.URLError as e:
        print("FAIL: is the API running? uvicorn src.main:app --reload", file=sys.stderr)
        print(e, file=sys.stderr)
        return 1

    print("health:", health.get("status"))
    print("system:", system.get("product"), "| llm:", system.get("layers", {}).get("llm_gateway", {}).get("resolved_backend"))
    print("capabilities:", system.get("capability_summary"))
    print("agents llm:", status.get("resolved_llm_backend"), "| redis_healthy:", status.get("redis_healthy"))
    print("platform:", status.get("platform"))
    sc = roadmap.get("summary_counts") or {}
    print("roadmap counts:", sc)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
