#!/usr/bin/env python3
"""
Quick OpenAI API reachability check (models list + optional chat).
Run from repo root or backend:  python scripts/check_openai.py

Uses OPENAI_API_KEY from the environment (same as the app).
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

# Allow `python scripts/check_openai.py` from backend/ (src.* imports).
_BACKEND_ROOT = Path(__file__).resolve().parent.parent
if str(_BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(_BACKEND_ROOT))

try:
    import httpx
except ImportError:
    print("Install httpx: pip install httpx", file=sys.stderr)
    sys.exit(2)

from src.agents.llm_gateway import _openai_model_requires_max_completion_tokens


def main() -> int:
    key = (os.environ.get("OPENAI_API_KEY") or "").strip()
    if not key:
        print("OPENAI_API_KEY is not set.", file=sys.stderr)
        return 1
    base = (os.environ.get("OPENAI_BASE_URL") or "https://api.openai.com/v1").rstrip("/")
    headers = {"Authorization": f"Bearer {key}"}
    timeout = 25.0
    with httpx.Client(timeout=timeout) as client:
        r = client.get(f"{base}/models", headers=headers)
        print(f"GET {base}/models -> HTTP {r.status_code}")
        if r.status_code >= 400:
            print(r.text[:800])
            return 1
        data = r.json()
        ids = [m.get("id", "") for m in data.get("data", [])][:8]
        print("Sample model ids:", ", ".join(ids) or "(none)")

        model = os.environ.get("OPENAI_CHAT_MODEL", "gpt-5.4-nano")
        body_base = {
            "model": model,
            "messages": [{"role": "user", "content": "Reply with exactly: ok"}],
        }
        # Match llm_gateway: gpt-5.* / o-series use max_completion_tokens; others max_tokens.
        if _openai_model_requires_max_completion_tokens(model):
            body = {**body_base, "max_completion_tokens": 8}
        else:
            body = {**body_base, "max_tokens": 8}
        r2 = client.post(
            f"{base}/chat/completions",
            headers={**headers, "Content-Type": "application/json"},
            json=body,
        )
        if r2.status_code >= 400:
            # One swap retry for proxies / dated API quirks (mirrors llm_gateway retry idea).
            alt = {**body_base}
            if "max_completion_tokens" in body:
                alt["max_tokens"] = 8
            else:
                alt["max_completion_tokens"] = 8
            r2 = client.post(
                f"{base}/chat/completions",
                headers={**headers, "Content-Type": "application/json"},
                json=alt,
            )
        print(f"POST {base}/chat/completions (model={model}) -> HTTP {r2.status_code}")
        if r2.status_code >= 400:
            print(r2.text[:800])
            return 1
        out = r2.json()
        msg = (out.get("choices") or [{}])[0].get("message", {}).get("content", "")
        print("Chat reply:", repr(msg.strip()[:200]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
