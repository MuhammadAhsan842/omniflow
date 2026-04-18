"""
Omni data-plane schema snapshot — single source of truth for KPI / agent / system health.

Uses SQLAlchemy inspector (sync) via AsyncSession.run_sync; no secrets, safe for operators.
"""

from __future__ import annotations

from typing import Any, Dict, List, Literal

from sqlalchemy import inspect
from sqlalchemy.ext.asyncio import AsyncSession

# Tables required for Command Center segments (match SQLAlchemy __tablename__)
_SCHEMA_TABLES: tuple[str, ...] = (
    "jobs",
    "candidates",
    "invoices",
    "workflows",
    "activity_logs",
)

SignalLevel = Literal["high", "medium", "low"]


def _table_flags(sync_session) -> Dict[str, bool]:
    # run_sync passes a sync Session; Inspector expects Engine/Connection, not Session.
    bind = sync_session.get_bind()
    ins = inspect(bind)
    return {name: bool(ins.has_table(name)) for name in _SCHEMA_TABLES}


async def take_schema_snapshot(db: AsyncSession) -> Dict[str, Any]:
    """
    Return which core Omni tables exist + derived readiness flags.
    """
    try:
        present = await db.run_sync(_table_flags)
    except Exception as e:
        return {
            "ok": False,
            "error": str(e)[:200],
            "tables": {n: False for n in _SCHEMA_TABLES},
            "missing": list(_SCHEMA_TABLES),
            "readiness": {
                "talent_metrics": False,
                "finance_metrics": False,
                "workflow_kpis": False,
                "activity_counters": False,
            },
            "overall_signal": "low",
        }

    missing = [n for n, ok in present.items() if not ok]
    readiness = {
        "talent_metrics": bool(present.get("jobs") and present.get("candidates")),
        "finance_metrics": bool(present.get("invoices")),
        "workflow_kpis": bool(present.get("workflows")),
        "activity_counters": bool(present.get("activity_logs")),
    }
    n_ok = sum(1 for v in readiness.values() if v)
    if n_ok >= 4:
        overall: SignalLevel = "high"
    elif n_ok >= 2:
        overall = "medium"
    else:
        overall = "low"

    return {
        "ok": True,
        "tables": present,
        "missing": missing,
        "readiness": readiness,
        "overall_signal": overall,
    }


def build_data_plane_payload(
    snapshot: Dict[str, Any],
    *,
    workflow_attempted: bool,
    workflow_ok: bool,
    activity_attempted: bool,
    activity_ok: bool,
    observability_events: List[str],
) -> Dict[str, Any]:
    """Assemble the `data_plane` object returned on GET /dashboard/kpis."""
    readiness = snapshot.get("readiness") or {}
    wf_r = bool(readiness.get("workflow_kpis"))
    act_r = bool(readiness.get("activity_counters"))

    def _wf_seg() -> Dict[str, Any]:
        if not wf_r:
            return {
                "status": "unavailable",
                "detail": "Requires `workflows` table (run Alembic migrations).",
            }
        if not workflow_attempted:
            return {"status": "unavailable", "detail": "Workflow queries were not executed."}
        if workflow_ok:
            return {"status": "ok", "detail": None}
        return {"status": "degraded", "detail": "ORM query failed against `workflows` (see server logs)."}

    def _act_seg() -> Dict[str, Any]:
        if not act_r:
            return {
                "status": "unavailable",
                "detail": "Requires `activity_logs` table (run migrations).",
            }
        if not activity_attempted:
            return {"status": "unavailable", "detail": "Activity queries were not executed."}
        if activity_ok:
            return {"status": "ok", "detail": None}
        return {"status": "degraded", "detail": "ORM query failed against `activity_logs` (see server logs)."}

    delta_ok = (
        wf_r
        and act_r
        and workflow_attempted
        and workflow_ok
        and activity_attempted
        and activity_ok
    )

    return {
        "version": 1,
        "schema_probe": "sqlalchemy.inspect.has_table",
        "overall_signal": snapshot.get("overall_signal", "low"),
        "tables_present": snapshot.get("tables", {}),
        "missing_tables": snapshot.get("missing", []),
        "segments": {
            "talent_metrics": {
                "status": "ok" if readiness.get("talent_metrics") else "unavailable",
                "detail": None
                if readiness.get("talent_metrics")
                else "Requires `jobs` and `candidates` tables (run migrations).",
            },
            "finance_metrics": {
                "status": "ok" if readiness.get("finance_metrics") else "unavailable",
                "detail": None
                if readiness.get("finance_metrics")
                else "Requires `invoices` table (run migrations).",
            },
            "workflow_counters": _wf_seg(),
            "activity_counters": _act_seg(),
            "delta_windows": {
                "status": "ok" if delta_ok else "degraded",
                "detail": None
                if delta_ok
                else "Rolling 30d vs prior 30d need successful workflow + activity queries.",
            },
        },
        "observability_events": observability_events,
    }
