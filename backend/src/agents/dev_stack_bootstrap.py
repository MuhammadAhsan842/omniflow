"""
Best-effort Docker Compose bring-up for local Redis + Ollama (optional).

Production and most deployments still manage Redis / LLM outside the app. When
``OMNI_DEV_STACK_AUTO_START`` is true, startup can run ``docker compose up -d``
once if the wait-event Redis ping fails — see ``try_auto_start_dev_stack``.
"""

from __future__ import annotations

import asyncio
import logging
import shutil
import subprocess
from pathlib import Path
from typing import Any, Dict

from src.config import settings

logger = logging.getLogger(__name__)

_last_bootstrap: Dict[str, Any] = {
    "ran": False,
    "skipped_reason": None,
    "ok": None,
    "detail": None,
}


def get_last_dev_stack_bootstrap() -> Dict[str, Any]:
    return dict(_last_bootstrap)


def _default_compose_from_repo() -> Path | None:
    """``docker-compose.dev.yml`` at repo root (backend/src/agents → parents[3])."""
    here = Path(__file__).resolve()
    repo_root = here.parents[3]
    candidate = repo_root / "docker-compose.dev.yml"
    return candidate if candidate.is_file() else None


def _compose_path() -> Path | None:
    raw = (getattr(settings, "OMNI_DEV_STACK_COMPOSE_FILE", None) or "").strip()
    if raw:
        p = Path(raw).expanduser()
        if not p.is_absolute():
            p = Path.cwd() / p
        p = p.resolve()
        return p if p.is_file() else None
    return _default_compose_from_repo()


async def try_auto_start_dev_stack() -> None:
    """
    If enabled and Redis (wait bus) is down, run ``docker compose up -d`` once.

    Gated by ``DEBUG`` unless ``OMNI_DEV_STACK_AUTO_START_IGNORE_DEBUG`` is true
    (for containers where DEBUG stays false).
    """
    global _last_bootstrap
    _last_bootstrap.clear()
    _last_bootstrap.update(
        {
            "ran": False,
            "skipped_reason": None,
            "ok": None,
            "detail": None,
        }
    )

    if not getattr(settings, "OMNI_DEV_STACK_AUTO_START", False):
        _last_bootstrap["skipped_reason"] = "OMNI_DEV_STACK_AUTO_START=false"
        return

    if not getattr(settings, "OMNI_DEV_STACK_AUTO_START_IGNORE_DEBUG", False) and not getattr(
        settings, "DEBUG", False
    ):
        _last_bootstrap["skipped_reason"] = (
            "DEBUG=false (set DEBUG=true or OMNI_DEV_STACK_AUTO_START_IGNORE_DEBUG=true)"
        )
        return

    compose = _compose_path()
    if compose is None:
        _last_bootstrap["skipped_reason"] = (
            "OMNI_DEV_STACK_COMPOSE_FILE missing or not a file "
            "(e.g. absolute path to repo-root docker-compose.dev.yml)"
        )
        return

    if shutil.which("docker") is None:
        _last_bootstrap["skipped_reason"] = "docker CLI not on PATH"
        return

    from src.workflow.wait_event_bus import close_async_redis, redis_ping_ok

    try:
        if await redis_ping_ok(timeout_s=0.6):
            _last_bootstrap["skipped_reason"] = "redis already healthy"
            return
    except Exception:
        pass

    cwd = str(compose.parent)
    cmd = ["docker", "compose", "-f", str(compose), "up", "-d"]

    def _run() -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            cmd,
            cwd=cwd,
            capture_output=True,
            text=True,
            timeout=180,
        )

    logger.warning(
        "omniflow.dev_stack: Redis down — running %s (cwd=%s)",
        " ".join(cmd),
        cwd,
    )
    _last_bootstrap["ran"] = True

    try:
        proc = await asyncio.to_thread(_run)
    except Exception as e:
        _last_bootstrap["ok"] = False
        _last_bootstrap["detail"] = str(e)[:500]
        logger.error("omniflow.dev_stack: compose failed: %s", e)
        return

    if proc.returncode != 0:
        _last_bootstrap["ok"] = False
        _last_bootstrap["detail"] = (proc.stderr or proc.stdout or "")[:800]
        logger.error(
            "omniflow.dev_stack: docker compose exit %s: %s",
            proc.returncode,
            _last_bootstrap["detail"],
        )
        return

    await close_async_redis()
    await asyncio.sleep(1.2)
    ok = await redis_ping_ok(timeout_s=2.0)
    _last_bootstrap["ok"] = ok
    _last_bootstrap["detail"] = (proc.stdout or "")[-400:] or "compose up -d finished"
    if ok:
        logger.info("omniflow.dev_stack: Redis reachable after compose up")
    else:
        logger.warning(
            "omniflow.dev_stack: compose succeeded but Redis ping still false — check REDIS_URL=%s",
            settings.REDIS_URL,
        )
