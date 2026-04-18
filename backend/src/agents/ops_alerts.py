"""Operator-facing alerts for degraded but non-fatal runtime (Redis, LLM)."""

from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional
from urllib.parse import urlparse

from src.config import settings

logger = logging.getLogger(__name__)


async def probe_workflows_table_present() -> Optional[bool]:
    """
    True if the ``workflows`` table exists (Alembic 002_phase2_modules).
    None only if the database could not be reached (down, wrong URL, etc.).

    Uses the same inspector pattern as ``schema_snapshot`` (bind from sync session),
    because ``run_sync`` receives a sync ORM Session — not a raw connection.
    """
    try:
        from sqlalchemy import inspect as sa_inspect

        from src.db.session import async_session

        async with async_session() as session:

            def _has(sync_session) -> bool:
                bind = sync_session.get_bind()
                return bool(sa_inspect(bind).has_table("workflows"))

            return await session.run_sync(_has)
    except Exception as e:
        logger.warning("workflows schema probe failed: %s", e, exc_info=True)
        return None

LOCAL_DEV_STACK_HINT: Dict[str, str] = {
    "compose_file": "docker-compose.dev.yml",
    "from_repo_root": "docker compose -f docker-compose.dev.yml up -d",
    "helper_script": "backend/scripts/dev_stack_up.sh",
    "migrations": "cd backend && ./venv/bin/python -m alembic upgrade head",
    "migrations_helper": "backend/scripts/migrate.sh",
    "auto_start_env": "OMNI_DEV_STACK_AUTO_START=true + DEBUG=true (OMNI_DEV_STACK_COMPOSE_FILE defaults to repo-root docker-compose.dev.yml)",
    "note": "Redis + Ollama for cross-worker wait_event and local LLM; run Alembic so `workflows` exists (revision 002_phase2_modules).",
}


def redis_host_port_hint(url: str) -> str:
    try:
        p = urlparse(url)
        host = p.hostname or "?"
        port = f":{p.port}" if p.port else ""
        return f"{host}{port}"
    except Exception:
        return "(invalid REDIS_URL)"


def build_operational_alerts(
    *,
    redis_ok: Optional[bool],
    resolved_llm_backend: str,
    workflows_table_ok: Optional[bool] = None,
    job_queue_enabled: bool = False,
    job_worker_ok: Optional[bool] = None,
) -> List[Dict[str, Any]]:
    """
    ``redis_ok`` may be None when Redis was not probed — skip Redis alerts in that case.
    ``workflows_table_ok`` False means Phase 2 migration (``002_phase2_modules``) not applied.
    """
    alerts: List[Dict[str, Any]] = []
    if workflows_table_ok is False:
        alerts.append(
            {
                "severity": "error",
                "code": "workflows_table_missing",
                "title": "Database schema incomplete — `workflows` table missing",
                "detail": (
                    "Alembic revision 002_phase2_modules (Phase 2 modules) has not been applied. "
                    "Agent insights and workflow features need this table."
                ),
                "remediation_commands": [
                    "cd backend && ./venv/bin/python -m alembic upgrade head",
                    "From repo root: bash backend/scripts/migrate.sh",
                    "Check: cd backend && ./venv/bin/python -m alembic current",
                ],
            }
        )
    if redis_ok is False and getattr(settings, "OMNI_WAIT_EVENT_REDIS", True):
        alerts.append(
            {
                "severity": "warning",
                "code": "redis_unreachable",
                "title": "Redis not reachable for distributed coordination",
                "detail": (
                    f"REDIS_URL targets {redis_host_port_hint(settings.REDIS_URL)} but ping failed. "
                    "OmniFlow still runs: wait_event falls back to in-process asyncio (same worker only). "
                    "For multiple workers or separate API + worker processes, run Redis. "
                    "Single-process dev may set OMNI_WAIT_EVENT_REDIS=false to silence this."
                ),
                "remediation_commands": [
                    "From repo root: docker compose -f docker-compose.dev.yml up -d redis",
                    "One-off: docker run -d --name omniflow-redis -p 6379:6379 redis:7-alpine",
                    "Ensure backend/.env has REDIS_URL=redis://127.0.0.1:6379",
                ],
            }
        )
    if job_queue_enabled and job_worker_ok is False:
        alerts.append(
            {
                "severity": "warning",
                "code": "job_queue_worker_missing",
                "title": "Async job queue enabled but no healthy worker heartbeat",
                "detail": (
                    "AGENTS_JOB_QUEUE_ENABLED=true, but no worker heartbeat is visible. "
                    "Enqueued runs may remain queued until a worker starts."
                ),
                "remediation_commands": [
                    "Start worker: cd backend && ./venv/bin/python -m src.agents.job_runner",
                    "Ensure REDIS_URL is reachable by both API and worker",
                    "Check /api/v1/agents/status -> job_queue.worker",
                ],
            }
        )
    if resolved_llm_backend == "offline":
        alerts.append(
            {
                "severity": "warning",
                "code": "llm_offline",
                "title": "No cloud LLM configured — planner uses offline stub",
                "detail": (
                    "LLM_MODE resolved to offline (no API keys and no reachable Ollama, or Ollama disabled). "
                    "Agent runs use a short 2-step placeholder plan until an LLM is available."
                ),
                "remediation_commands": [
                    "Cloud: set OPENAI_API_KEY (and optional OPENAI_CHAT_MODEL) in backend/.env, restart API.",
                    "Local: from repo root `docker compose -f docker-compose.dev.yml up -d ollama`, then "
                    "`docker exec -it omniflow_dev_ollama ollama pull qwen3.5:0.8b`",
                    "Host Ollama: install from https://ollama.com then `ollama pull qwen3.5:0.8b`",
                    "Set OLLAMA_BASE_URL=http://127.0.0.1:11434 and OLLAMA_FALLBACK_ENABLED=true",
                    "Smoke-test: python backend/scripts/check_openai.py (requires OPENAI_API_KEY)",
                ],
            }
        )
    return alerts
