"""Aggregate metrics from real Omni + agent tables (process mining v1)."""

from __future__ import annotations

from collections import Counter
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Tuple

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.agents.persistence import HumanInterrupt
from src.config import settings
from src.workflow.omni_models import OmniSLAEvent, OmniWorkflowDefinition, OmniWorkflowRun


def _use_time_window() -> bool:
    """SQLite datetime comparisons are unreliable across drivers; skip window filter in that case."""
    return "sqlite" not in (settings.DATABASE_URL or "").lower()


async def process_intelligence_snapshot(
    session: AsyncSession,
    *,
    tenant_id: str,
    window_days: int = 30,
) -> Dict[str, Any]:
    since = datetime.now(timezone.utc) - timedelta(days=window_days)
    tw = _use_time_window()

    # Workflow runs by status
    stmt = select(OmniWorkflowRun.status, func.count()).where(OmniWorkflowRun.tenant_id == tenant_id)
    if tw:
        stmt = stmt.where(OmniWorkflowRun.created_at >= since)
    stmt = stmt.group_by(OmniWorkflowRun.status)
    res = await session.execute(stmt)
    run_by_status = {row[0]: int(row[1]) for row in res.all()}

    stmt_all = select(OmniWorkflowRun).where(OmniWorkflowRun.tenant_id == tenant_id)
    if tw:
        stmt_all = stmt_all.where(OmniWorkflowRun.created_at >= since)
    res2 = await session.execute(stmt_all)
    runs: List[OmniWorkflowRun] = list(res2.scalars().all())

    trace_lens: List[int] = []
    for r in runs:
        t = r.trace_json
        if isinstance(t, list):
            trace_lens.append(len(t))
        elif isinstance(t, dict):
            trace_lens.append(len(t))
    avg_trace = (
        round(sum(trace_lens) / len(trace_lens), 2) if trace_lens else None
    )

    # Human interrupts funnel
    hi_stmt = select(HumanInterrupt.status, func.count()).where(
        HumanInterrupt.tenant_id == tenant_id,
    )
    if tw:
        hi_stmt = hi_stmt.where(HumanInterrupt.created_at >= since)
    hi_stmt = hi_stmt.group_by(HumanInterrupt.status)
    hi_res = await session.execute(hi_stmt)
    interrupt_by_status = {row[0]: int(row[1]) for row in hi_res.all()}

    sla_stmt = select(func.count()).where(OmniSLAEvent.tenant_id == tenant_id)
    if tw:
        sla_stmt = sla_stmt.where(OmniSLAEvent.created_at >= since)
    sla_n = int((await session.execute(sla_stmt)).scalar_one() or 0)

    def_stmt = select(func.count()).where(
        OmniWorkflowDefinition.tenant_id == tenant_id,
        OmniWorkflowDefinition.is_active.is_(True),
    )
    active_defs = int((await session.execute(def_stmt)).scalar_one() or 0)

    return {
        "window_days": window_days,
        "tenant_id": tenant_id,
        "omni_workflow_runs": {
            "by_status": run_by_status,
            "total_in_window": len(runs),
            "avg_trace_steps": avg_trace,
        },
        "human_interrupts": {"by_status": interrupt_by_status},
        "sla_events_in_window": sla_n,
        "active_workflow_definitions": active_defs,
        "notes": "Derived from omni_workflow_runs, human_interrupts, omni_sla_events, omni_workflow_definitions.",
    }


def discover_transition_edges_from_runs(runs: List[OmniWorkflowRun]) -> Dict[str, Any]:
    """Heuristic control-flow discovery from trace_json (list of steps)."""
    pairs: Counter[Tuple[str, str]] = Counter()
    for r in runs:
        t = r.trace_json
        if not isinstance(t, list):
            continue
        ids: List[str] = []
        for step in t:
            if isinstance(step, dict):
                nid = step.get("node") or step.get("node_id") or step.get("id")
                if nid is not None:
                    ids.append(str(nid))
            elif isinstance(step, str):
                ids.append(step)
        for a, b in zip(ids, ids[1:]):
            if a != b:
                pairs[(a, b)] += 1
    edges = [
        {"from": a, "to": b, "count": c}
        for (a, b), c in sorted(pairs.items(), key=lambda x: -x[1])[:50]
    ]
    return {
        "edges": edges,
        "unique_edge_count": len(pairs),
        "note": "Derived from omni_workflow_runs.trace_json step order; not full Petri-net discovery.",
    }


async def discover_process_edges(
    session: AsyncSession,
    *,
    tenant_id: str,
    window_days: int = 30,
) -> Dict[str, Any]:
    since = datetime.now(timezone.utc) - timedelta(days=window_days)
    tw = _use_time_window()
    stmt = select(OmniWorkflowRun).where(OmniWorkflowRun.tenant_id == tenant_id)
    if tw:
        stmt = stmt.where(OmniWorkflowRun.created_at >= since)
    res = await session.execute(stmt)
    runs = list(res.scalars().all())
    out = discover_transition_edges_from_runs(runs)
    out["window_days"] = window_days
    out["runs_scanned"] = len(runs)
    return out


def roi_stub(
    *,
    assumed_minutes_saved_per_run: float = 15.0,
    hourly_cost_usd: float = 75.0,
    runs_completed: int = 0,
) -> Dict[str, Any]:
    """Illustrative ROI; plug real time-study data later."""
    hours = runs_completed * (assumed_minutes_saved_per_run / 60.0)
    return {
        "estimated_hours_saved": round(hours, 2),
        "estimated_usd": round(hours * hourly_cost_usd, 2),
        "formula": "runs × minutes_saved_per_run / 60 × hourly_cost",
        "disclaimer": "Heuristic only — calibrate with process mining baselines.",
    }
