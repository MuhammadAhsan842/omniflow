"""Heuristic anomaly signals from Omni + agent tables (no external time-series DB)."""

from __future__ import annotations

from typing import Any, Dict, List

from sqlalchemy.ext.asyncio import AsyncSession

from src.agents.persistence import list_pending_human_interrupts
from src.workflow.process_mining import process_intelligence_snapshot


async def run_anomaly_scan(
    session: AsyncSession,
    *,
    tenant_id: str,
    scope: str,
    window_days: int,
) -> Dict[str, Any]:
    """
    Scope is informational (e.g. workflows, finance); metrics are tenant-wide Omni/agent data.
    """
    snap = await process_intelligence_snapshot(
        session, tenant_id=tenant_id, window_days=min(max(window_days, 1), 365)
    )
    runs_block = snap.get("omni_workflow_runs") or {}
    by_status: Dict[str, int] = runs_block.get("by_status") or {}
    total = int(runs_block.get("total_in_window") or 0)
    failed = int(by_status.get("failed", 0)) + int(by_status.get("error", 0))
    running = int(by_status.get("running", 0))

    sla_n = int(snap.get("sla_events_in_window") or 0)
    pending_rows = await list_pending_human_interrupts(session, tenant_id=tenant_id, limit=200)
    backlog = len(pending_rows)

    failure_rate = failed / max(1, total)
    sla_pressure = sla_n / max(1, total)

    flags: List[Dict[str, Any]] = []

    if total >= 5 and failure_rate >= 0.25:
        flags.append(
            {
                "type": "failure_rate",
                "severity": "high",
                "message": f"Elevated workflow failure rate ({failure_rate:.0%}) over {window_days}d window.",
                "metrics": {"failed": failed, "total_runs": total},
            }
        )
    elif total >= 3 and failure_rate >= 0.12:
        flags.append(
            {
                "type": "failure_rate",
                "severity": "warning",
                "message": f"Workflow failures above baseline ({failure_rate:.0%}).",
                "metrics": {"failed": failed, "total_runs": total},
            }
        )

    if sla_n >= 8 or (total >= 5 and sla_pressure >= 0.4):
        flags.append(
            {
                "type": "sla_pressure",
                "severity": "high" if sla_n >= 12 else "warning",
                "message": f"SLA events ({sla_n}) are high relative to run volume.",
                "metrics": {"sla_events": sla_n, "total_runs": total},
            }
        )

    if backlog >= 15:
        flags.append(
            {
                "type": "hitl_backlog",
                "severity": "high",
                "message": f"Human approval backlog is large ({backlog} pending interrupts).",
                "metrics": {"pending_interrupts": backlog},
            }
        )
    elif backlog >= 6:
        flags.append(
            {
                "type": "hitl_backlog",
                "severity": "warning",
                "message": f"Pending human interrupts: {backlog}.",
                "metrics": {"pending_interrupts": backlog},
            }
        )

    if not flags:
        flags.append(
            {
                "type": "nominal",
                "severity": "info",
                "message": "No strong anomaly signals in current window (heuristic scan).",
                "metrics": {
                    "total_runs": total,
                    "failed": failed,
                    "running": running,
                    "sla_events": sla_n,
                    "pending_interrupts": backlog,
                },
            }
        )

    return {
        "scope": scope,
        "window_days": window_days,
        "tenant_id": tenant_id,
        "summary": {
            "failure_rate": round(failure_rate, 4),
            "sla_events": sla_n,
            "pending_interrupts": backlog,
        },
        "flags": flags,
        "notes": "Heuristic thresholds on Omni workflow runs, SLA events, and HITL backlog — tune for your SLOs.",
    }
