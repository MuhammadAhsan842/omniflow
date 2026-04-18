"""
Unified system surface for the agentic stack: one JSON for operators and UIs.

Public endpoints (no auth) — safe for load balancers and dashboards.
"""

from __future__ import annotations

import asyncio
import time
from typing import Any, Dict

from fastapi import APIRouter, Query
from sqlalchemy import text

from src.agents.capability_matrix import get_product_capability_matrix
from src.agents.llm_gateway import get_resolved_llm_backend
from src.agents.job_queue import queue_depth, worker_health
from src.agents.ops_alerts import (
    LOCAL_DEV_STACK_HINT,
    build_operational_alerts,
    probe_workflows_table_present,
)
from src.config import settings
from src.db.session import engine

router = APIRouter()


async def _db_ok() -> tuple[bool, float | None]:
    t0 = time.perf_counter()
    try:
        async with asyncio.timeout(2.5):
            async with engine.connect() as conn:
                await conn.execute(text("SELECT 1"))
        ms = (time.perf_counter() - t0) * 1000
        return True, round(ms, 2)
    except Exception:
        return False, None


@router.get("/status")
async def system_status(
    deep: bool = Query(
        False,
        description="If true, run DB + Redis probes (may take a few seconds on cold networks).",
    ),
) -> Dict[str, Any]:
    """
    Full-stack snapshot: LLM, orchestration, DB, Redis wait bus, capability counts, key URLs.
    """
    redis_async_ok: bool | None = None
    db_ok: bool | None = None
    db_ms: float | None = None
    omni_schema: Dict[str, Any] | None = None
    if deep:
        try:
            from src.workflow.wait_event_bus import redis_ping_ok

            redis_async_ok = await redis_ping_ok(timeout_s=0.75)
        except Exception:
            redis_async_ok = False
        db_ok, db_ms = await _db_ok()
        try:
            from src.db.session import async_session
            from src.modules.dashboard.schema_snapshot import take_schema_snapshot

            async with async_session() as s:
                omni_schema = await take_schema_snapshot(s)
        except Exception as e:
            omni_schema = {"ok": False, "error": str(e)[:200]}

    rm = get_product_capability_matrix()
    summary = rm.get("summary_counts") or {}

    llm = get_resolved_llm_backend()
    workflows_table_ok = await probe_workflows_table_present()
    jq_depth = queue_depth()
    jq_worker = worker_health(
        stale_after_seconds=int(getattr(settings, "AGENTS_JOB_WORKER_STALE_SECONDS", 120))
    )
    overall_ok = True
    if deep and db_ok is not None:
        overall_ok = bool(db_ok)

    layers: Dict[str, Any] = {
        "llm_gateway": {
            "resolved_backend": llm,
            "llm_mode": settings.LLM_MODE,
            "openai_configured": bool((settings.OPENAI_API_KEY or "").strip()),
        },
        "agents": {
            "orchestration": "goal → plan_dag → parallel_waves → replan_on_failure",
            "omni_plan_max_passes": settings.OMNI_PLAN_MAX_PASSES,
            "hitl_pause_enabled": settings.OMNI_HITL_PAUSE_ENABLED,
            "auth_disabled_dev": settings.AGENTS_AUTH_DISABLED,
            "job_queue_enabled": bool(settings.AGENTS_JOB_QUEUE_ENABLED),
            "job_queue_depth": jq_depth,
            "job_queue_worker": jq_worker,
        },
        "omni_platform": {
            "api_prefix": "/api/v1/omni",
            "wait_event_redis_enabled": getattr(settings, "OMNI_WAIT_EVENT_REDIS", True),
            "redis_coordination_healthy": redis_async_ok,
        },
        "database": {
            "reachable": db_ok,
            "latency_ms": db_ms,
            "workflows_table_present": workflows_table_ok,
            "note": None
            if deep
            else "Pass deep=true to probe DB (asyncpg may block briefly on slow networks).",
        },
    }
    if deep and omni_schema is not None:
        layers["omni_schema"] = omni_schema

    op_alerts = build_operational_alerts(
        redis_ok=redis_async_ok if deep else None,
        resolved_llm_backend=llm,
        workflows_table_ok=workflows_table_ok,
        job_queue_enabled=bool(settings.AGENTS_JOB_QUEUE_ENABLED),
        job_worker_ok=jq_worker.get("ok") if isinstance(jq_worker, dict) else None,
    )

    return {
        "service": "omniflow-backend",
        "version": settings.APP_VERSION,
        "product": settings.APP_NAME,
        "deep_checks": deep,
        "workflows_table_present": workflows_table_ok,
        "healthy": overall_ok if deep else None,
        "operational_alerts": op_alerts,
        "operational_ok": len(op_alerts) == 0,
        "local_dev_dependencies": dict(LOCAL_DEV_STACK_HINT),
        "layers": layers,
        "capability_summary": summary,
        "engineering_notes": rm.get("engineering_notes"),
        "urls": {
            "openapi": "/docs",
            "system_status_deep": "/api/v1/system/status?deep=1",
            "system_capabilities": "/api/v1/system/capabilities",
            "agents_status": "/api/v1/agents/status",
            "agents_roadmap": "/api/v1/agents/roadmap",
            "agents_run": "POST /api/v1/agents/run",
            "agents_nl_query": "POST /api/v1/agents/query/nl",
            "omni_platform": "/api/v1/omni",
            "integrations_capabilities": "/api/v1/integrations/capabilities",
            "integrations_catalog": "/api/v1/integrations/catalog",
            "process_intelligence_overview": "/api/v1/process-intelligence/overview",
            "analytics_bi_reports": "/api/v1/analytics/bi/reports",
            "analytics_schedules": "/api/v1/analytics/schedules",
            "executive_command_center": "/api/v1/executive/command-center",
            "executive_decision_inbox": "/api/v1/executive/decision-inbox",
            "integrations_health": "/api/v1/integrations/health",
            "process_intel_simulation": "/api/v1/process-intelligence/simulation/preview",
            "process_intel_discovery": "/api/v1/process-intelligence/discovery/edges",
            "analytics_benchmark": "/api/v1/analytics/benchmark/compare",
            "analytics_export_connectors": "/api/v1/analytics/export/connectors",
            "executive_okrs": "/api/v1/executive/okrs",
            "executive_kanban": "/api/v1/executive/kanban-board",
            "omni_custom_records": "/api/v1/omni/data/custom-records",
            "integrations_field_mappings": "/api/v1/integrations/field-mappings",
            "integrations_sync_jobs": "/api/v1/integrations/sync-jobs",
            "agents_dataops": "POST /api/v1/agents/dataops/self-verify",
            "agents_langgraph": "POST /api/v1/agents/langgraph/run-demo",
            "analytics_oauth_google": "/api/v1/analytics/oauth/google/start-url",
            "executive_notifications": "/api/v1/executive/notifications",
            "executive_forecast": "/api/v1/executive/predictive-forecast",
            "health": "/health",
        },
    }


@router.get("/capabilities")
async def system_capabilities() -> Dict[str, Any]:
    """Same structured matrix as GET /api/v1/agents/roadmap (single import path)."""
    return get_product_capability_matrix()
