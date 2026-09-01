"""DuckDuckGo text search for domain agents (optional, rate-limited)."""

from __future__ import annotations

import asyncio
import logging
import time
from typing import List, Tuple

from src.agents.context import run_context_get
from src.agents.persistence import log_tool_call
from src.config import settings

logger = logging.getLogger(__name__)

try:
    # `duckduckgo_search` was renamed to `ddgs` (v9+); prefer the new package
    # because the old one returns zero hits against DuckDuckGo's current
    # anti-bot defenses. Fall back to the legacy name only for older installs.
    try:
        from ddgs import DDGS  # type: ignore[import-not-found]
    except ImportError:
        from duckduckgo_search import DDGS  # type: ignore[no-redef]

    _HAS_DDG = True
except ImportError:
    _HAS_DDG = False
    DDGS = None  # type: ignore[misc, assignment]


async def _audit_tool(
    agent: str,
    tool_name: str,
    ok: bool,
    duration_ms: int,
    args_preview: str,
) -> None:
    ctx = run_context_get()
    db = ctx.get("db")
    tenant_id = ctx.get("tenant_id")
    if not db or not tenant_id:
        return
    try:
        await log_tool_call(
            db,
            tenant_id=tenant_id,
            agent=agent,
            tool_name=tool_name,
            ok=ok,
            duration_ms=duration_ms,
            args_preview=args_preview[:400],
            correlation_id=ctx.get("correlation_id"),
        )
    except Exception as e:
        logger.debug("ddg tool audit skipped: %s", e)


def _ddg_text_sync(queries: List[str]) -> Tuple[str, List[str]]:
    """Return (snippet block, trace lines). Runs in a worker thread."""
    traces: List[str] = []
    chunks: List[str] = []
    if not _HAS_DDG:
        return "", ["ddg:package_missing"]
    if not queries or not settings.DDG_WEB_SEARCH_ENABLED:
        return "", []

    max_q = settings.DDG_MAX_QUERIES_PER_AGENT
    max_r = settings.DDG_MAX_RESULTS_PER_QUERY

    for q in queries[:max_q]:
        t0 = time.monotonic()
        try:
            assert DDGS is not None
            with DDGS() as ddgs:
                results = list(ddgs.text(q, max_results=max_r))
            ms = int((time.monotonic() - t0) * 1000)
            traces.append(f"ddg:text:{q[:48]}:hits={len(results)}:{ms}ms")
            chunks.append(f"### Query: {q}\n")
            for i, r in enumerate(results[:max_r], 1):
                title = (r.get("title") or "")[:220]
                body = (r.get("body") or "")[:450]
                href = (r.get("href") or "")[:400]
                chunks.append(f"{i}. **{title}**\n   {body}\n   {href}\n")
        except Exception as e:
            logger.warning("DuckDuckGo search failed for %r: %s", q[:40], e)
            traces.append(f"ddg:error:{q[:40]}")
            chunks.append(f"### Query: {q}\n(error: {e!s})\n")

    return "\n".join(chunks).strip(), traces


async def run_duckduckgo_searches(agent: str, queries: List[str]) -> Tuple[str, List[str]]:
    """
    Run DuckDuckGo text searches off the event loop; returns snippet text and trace lines.
    """
    if not queries or not settings.DDG_WEB_SEARCH_ENABLED:
        return "", []

    t0 = time.monotonic()
    text, traces = await asyncio.to_thread(_ddg_text_sync, queries)
    ms = int((time.monotonic() - t0) * 1000)

    preview = " | ".join(queries[: settings.DDG_MAX_QUERIES_PER_AGENT])[:380]
    ok = _HAS_DDG and not any(t.startswith("ddg:error") for t in traces)
    await _audit_tool(agent, "duckduckgo_text", ok, ms, preview)

    return text, traces
