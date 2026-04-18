"""Process intelligence endpoints backed by real Omni + HITL tables."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any, Dict

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.agents.deps import require_agents_permission
from src.agents.persistence import HumanInterrupt
from src.config import settings
from src.db.session import get_db
from src.workflow.process_mining import (
    discover_process_edges,
    process_intelligence_snapshot,
    roi_stub,
)

router = APIRouter()


def _use_time_window() -> bool:
    return "sqlite" not in (settings.DATABASE_URL or "").lower()


@router.get("/overview")
async def process_overview(
    window_days: int = 30,
    current_user: dict = Depends(require_agents_permission("agents:graph:run")),
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    base = await process_intelligence_snapshot(
        db,
        tenant_id=current_user["tenant_id"],
        window_days=min(max(window_days, 1), 365),
    )
    runs = base.get("omni_workflow_runs") or {}
    total = int(runs.get("total_in_window") or 0)
    roi = roi_stub(runs_completed=total)
    return {
        **base,
        "roi_estimate": roi,
        "advanced": {
            "simulation": "GET /api/v1/process-intelligence/simulation/preview",
            "capacity_planning": "GET /api/v1/process-intelligence/capacity/snapshot",
            "handoff_scoring": "GET /api/v1/process-intelligence/handoff/scores",
            "discovery": "GET /api/v1/process-intelligence/discovery/edges",
        },
    }


@router.get("/discovery/edges")
async def process_discovery_edges(
    window_days: int = 30,
    current_user: dict = Depends(require_agents_permission("agents:graph:run")),
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    """Control-flow edge frequencies from stored run traces (process discovery v1)."""
    return await discover_process_edges(
        db,
        tenant_id=current_user["tenant_id"],
        window_days=min(max(window_days, 1), 365),
    )


@router.get("/mining/export")
async def export_mining_json(
    window_days: int = 30,
    current_user: dict = Depends(require_agents_permission("agents:graph:run")),
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    """JSON bundle for external process-mining tools (CSV glue later)."""
    return await process_intelligence_snapshot(
        db,
        tenant_id=current_user["tenant_id"],
        window_days=min(max(window_days, 1), 365),
    )


@router.get("/simulation/preview")
async def simulation_preview(
    window_days: int = 30,
    current_user: dict = Depends(require_agents_permission("agents:graph:run")),
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    """Heuristic what-if: deeper traces → more parallelization upside (until worker replay exists)."""
    wd = min(max(window_days, 1), 365)
    base = await process_intelligence_snapshot(
        db, tenant_id=current_user["tenant_id"], window_days=wd
    )
    runs = base.get("omni_workflow_runs") or {}
    avg_trace = runs.get("avg_trace_steps")
    at = float(avg_trace) if isinstance(avg_trace, (int, float)) else 5.0
    est = min(55.0, max(5.0, (at - 4.0) * 4.0))
    return {
        "window_days": wd,
        "scenario": "reduce_sequential_depth",
        "estimated_latency_reduction_pct": round(est, 1),
        "avg_trace_steps": avg_trace,
        "disclaimer": "Heuristic preview; full trace replay worker is roadmap.",
    }


@router.get("/capacity/snapshot")
async def capacity_snapshot(
    window_days: int = 30,
    current_user: dict = Depends(require_agents_permission("agents:graph:run")),
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    wd = min(max(window_days, 1), 365)
    base = await process_intelligence_snapshot(
        db, tenant_id=current_user["tenant_id"], window_days=wd
    )
    runs = base.get("omni_workflow_runs") or {}
    total = int(runs.get("total_in_window") or 0)
    hi = base.get("human_interrupts") or {}
    pending = int((hi.get("by_status") or {}).get("pending", 0))
    sla_n = int(base.get("sla_events_in_window") or 0)
    daily = total / max(1, wd)
    headroom = max(0, 15 - pending // 3 - sla_n // 4)
    return {
        "window_days": wd,
        "runs_in_window": total,
        "estimated_daily_run_rate": round(daily, 2),
        "human_interrupt_backlog": pending,
        "sla_events": sla_n,
        "recommended_max_concurrent_runs": max(1, min(50, 8 + headroom)),
        "disclaimer": "Rough capacity hint from backlog + SLA pressure; add queue metrics for production.",
    }


@router.get("/handoff/scores")
async def handoff_scores(
    window_days: int = 30,
    current_user: dict = Depends(require_agents_permission("agents:graph:run")),
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    tenant_id = current_user["tenant_id"]
    since = datetime.now(timezone.utc) - timedelta(days=min(max(window_days, 1), 365))
    tw = _use_time_window()
    stmt = select(func.count()).where(
        HumanInterrupt.tenant_id == tenant_id,
        HumanInterrupt.resolved_at.isnot(None),
    )
    if tw:
        stmt = stmt.where(HumanInterrupt.resolved_at >= since)
    resolved_n = int((await db.execute(stmt)).scalar_one() or 0)

    stmt_p = select(func.count()).where(
        HumanInterrupt.tenant_id == tenant_id,
        HumanInterrupt.status == "pending",
    )
    pending_n = int((await db.execute(stmt_p)).scalar_one() or 0)

    return {
        "window_days": window_days,
        "resolved_interrupts_in_window": resolved_n,
        "pending_interrupts_now": pending_n,
        "average_handoff_latency_hours": None,
        "disclaimer": "Counts from human_interrupts; add stage timestamps for true cross-team latency.",
    }
