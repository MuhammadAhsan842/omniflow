#!/usr/bin/env python3
"""
Smoke-test agent stack against local Ollama only (no Anthropic/OpenAI).

Usage (from backend/; defaults match src.config Settings):
  PYTHONPATH=src \\
  OPENAI_API_KEY= ACP_REDIS_ENABLED=false \\
  python scripts/test_ollama_agents.py

Optional overrides (if your Ollama library uses different tags):
  OLLAMA_MODEL=qwen3:latest OLLAMA_EMBEDDING_MODEL=nomic-embed-text:latest python scripts/test_ollama_agents.py

Pull default models (or set OLLAMA_MODEL / OLLAMA_EMBEDDING_MODEL in env for the script):
  bash scripts/pull_ollama_models.sh
"""

from __future__ import annotations

import asyncio
import json
import os
import sys
import urllib.error
import urllib.request

# Ensure fallbacks before importing app code
os.environ.setdefault("OPENAI_API_KEY", "")
os.environ.setdefault("ACP_REDIS_ENABLED", "false")
os.environ.setdefault("OLLAMA_FALLBACK_ENABLED", "true")
os.environ.setdefault("LLM_MODE", "ollama")
os.environ.setdefault("OPENAI_EMBEDDING_ENABLED", "false")
os.environ.setdefault("OLLAMA_MODEL", "qwen3.5:2b")
os.environ.setdefault("OLLAMA_EMBEDDING_MODEL", "qwen3-embedding:0.6b")


def _prepend_backend_to_path() -> None:
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    if root not in sys.path:
        sys.path.insert(0, root)


def _warn_missing_ollama_models(base_url: str, chat: str, embed: str) -> None:
    try:
        req = urllib.request.Request(f"{base_url.rstrip('/')}/api/tags")
        with urllib.request.urlopen(req, timeout=3) as resp:
            data = json.loads(resp.read().decode())
        names = {m.get("name", "") for m in data.get("models", [])}
    except (urllib.error.URLError, OSError, json.JSONDecodeError, ValueError):
        print("WARN: Ollama not reachable — start ollama serve or set OLLAMA_BASE_URL")
        return
    if chat not in names:
        print(f"WARN: chat model not installed — ollama pull {chat}")
    if embed not in names:
        print(f"WARN: embedding model not installed — ollama pull {embed}")


async def main() -> None:
    _prepend_backend_to_path()

    from src.agents.context import run_context_reset, run_context_set
    from src.agents.domain_runners import run_domain_agent
    from src.agents.embeddings import embed_summary
    from src.agents.omniflow import run_omniflow_async
    from src.config import settings

    print("Config:")
    print(f"  OLLAMA_BASE_URL={settings.OLLAMA_BASE_URL}")
    print(f"  OLLAMA_MODEL={settings.OLLAMA_MODEL}")
    print(f"  OLLAMA_EMBEDDING_MODEL={settings.OLLAMA_EMBEDDING_MODEL}")
    _warn_missing_ollama_models(
        settings.OLLAMA_BASE_URL,
        settings.OLLAMA_MODEL,
        settings.OLLAMA_EMBEDDING_MODEL,
    )
    print()

    print("1) Ollama embeddings")
    emb = await embed_summary("onboarding checklist for engineering hires")
    if emb:
        print(f"   OK — {len(emb)} dimensions")
    else:
        print("   SKIP/FAIL — pull OLLAMA_EMBEDDING_MODEL or set OPENAI_API_KEY")

    print("2) Growth agent (JSON tool output via Ollama)")
    tok = run_context_set(tenant_id="ollama-test", db=None, correlation_id="ollama-c1")
    try:
        r = await run_domain_agent(
            "growth",
            "Suggest one CRM health check and one lead search for a B2B SaaS pilot.",
            {},
        )
        print(f"   status={r.get('status')} crm_results={len(r.get('crm_results') or [])}")
        out = (r.get("output") or "")[:400]
        print(f"   output: {out!r}")
    finally:
        run_context_reset(tok)

    print("3) Full OmniFlow run (planner + waves)")
    out = await run_omniflow_async(
        "Plan lightweight steps to qualify one inbound lead this week",
        db=None,
        tenant_id="ollama-test",
    )
    if out.get("error"):
        print(f"   ERROR: {out['error'][:500]}")
    else:
        print(f"   done={out.get('done')} plan_len={len(out.get('plan') or [])}")
        msgs = out.get("messages") or []
        if msgs:
            print(f"   last_msg: {msgs[-1][:140]}...")


if __name__ == "__main__":
    asyncio.run(main())
