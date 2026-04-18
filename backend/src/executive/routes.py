"""Command center, decision inbox, OKRs, Kanban data, and executive roll-ups."""

from __future__ import annotations

import uuid
from typing import Any, Dict, List

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.auth.deps import require_user
from src.auth.models import User
from src.db.session import get_db
from src.agents.persistence import list_pending_human_interrupts
from src.workflow.omni_models import OmniOKR
from src.workflow.process_mining import process_intelligence_snapshot

router = APIRouter()


def _health_score_from_snapshot(snap: Dict[str, Any], pending_backlog: int) -> int:
    runs_block = snap.get("omni_workflow_runs") or {}
    by_status: Dict[str, int] = runs_block.get("by_status") or {}
    total = int(runs_block.get("total_in_window") or 0)
    failed = int(by_status.get("failed", 0)) + int(by_status.get("error", 0))
    sla_n = int(snap.get("sla_events_in_window") or 0)

    failure_rate = failed / max(1, total)
    sla_pressure = sla_n / max(1, total)

    score = 100.0
    score -= min(45.0, failure_rate * 120.0)
    score -= min(35.0, sla_pressure * 80.0)
    score -= min(20.0, pending_backlog * 1.2)
    return int(max(0, min(100, round(score))))


@router.get("/command-center")
async def command_center(
    window_days: int = Query(30, ge=1, le=365),
    current_user: User = Depends(require_user("workflow:trigger:create")),
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    """
    Unified executive snapshot: health score, bottleneck hint, predictive hints, HITL backlog.
    Complements module-specific GET /api/v1/dashboard/kpis.
    """
    tenant_id = str(current_user.tenant_id)
    snap = await process_intelligence_snapshot(
        db, tenant_id=tenant_id, window_days=window_days
    )
    pending = await list_pending_human_interrupts(db, tenant_id=tenant_id, limit=100)
    backlog = len(pending)

    health_score = _health_score_from_snapshot(snap, backlog)

    runs_block = snap.get("omni_workflow_runs") or {}
    avg_trace = runs_block.get("avg_trace_steps")
    bottleneck_hint: str | None = None
    if isinstance(avg_trace, (int, float)) and avg_trace > 12:
        bottleneck_hint = f"Average trace depth ({avg_trace}) is high — review parallelization and wait nodes."

    predictive: List[str] = []
    by_status: Dict[str, int] = runs_block.get("by_status") or {}
    total = int(runs_block.get("total_in_window") or 0)
    failed = int(by_status.get("failed", 0)) + int(by_status.get("error", 0))
    if total >= 5 and failed / max(1, total) > 0.2:
        predictive.append("Failure rate elevated — consider tightening validation steps before side effects.")
    if int(snap.get("sla_events_in_window") or 0) >= 5:
        predictive.append("SLA pressure detected — review timer thresholds and escalation paths.")
    if backlog >= 8:
        predictive.append("Human approval queue is deep — consider additional approvers or auto-approval rules.")

    return {
        "tenant_id": tenant_id,
        "window_days": window_days,
        "health_score": health_score,
        "health_score_scale": "0-100 heuristic from failure rate, SLA density, HITL backlog",
        "process": snap,
        "bottleneck_hint": bottleneck_hint,
        "predictive_hints": predictive,
        "human_interrupts_pending": backlog,
        "urls": {
            "dashboard_kpis": "/api/v1/dashboard/kpis",
            "decision_inbox": "/api/v1/executive/decision-inbox",
            "agents_pending": "/api/v1/agents/interrupts/pending",
            "process_intel": "/api/v1/process-intelligence/overview",
            "kanban_gantt_ui": "/planning (frontend)",
            "predictive_forecast": "/api/v1/executive/predictive-forecast",
            "notifications_inbox": "/api/v1/executive/notifications",
        },
    }


@router.get("/decision-inbox")
async def decision_inbox(
    limit: int = Query(50, ge=1, le=200),
    current_user: User = Depends(require_user("workflow:trigger:create")),
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    """Pending HITL items for this tenant (same underlying store as agents interrupts)."""
    rows = await list_pending_human_interrupts(
        db, tenant_id=str(current_user.tenant_id), limit=limit
    )
    return {
        "items": [
            {
                "id": r.id,
                "goal": r.goal[:2000],
                "interrupt_step_id": r.interrupt_step_id,
                "correlation_id": r.correlation_id,
                "thread_id": r.thread_id,
                "created_at": r.created_at.isoformat() if r.created_at else None,
            }
            for r in rows
        ],
        "resolve_via": "POST /api/v1/agents/interrupts/{id}/resolve",
    }


@router.get("/kanban-board")
async def kanban_board(
    window_days: int = Query(30, ge=1, le=365),
    current_user: User = Depends(require_user("workflow:trigger:create")),
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    """Column counts for workflow + HITL (UI Kanban/Gantt consumes this JSON)."""
    tenant_id = str(current_user.tenant_id)
    snap = await process_intelligence_snapshot(
        db, tenant_id=tenant_id, window_days=window_days
    )
    by_status: Dict[str, int] = (snap.get("omni_workflow_runs") or {}).get("by_status") or {}
    hi = (snap.get("human_interrupts") or {}).get("by_status") or {}
    return {
        "window_days": window_days,
        "columns": [
            {"id": "running", "title": "Running workflows", "count": int(by_status.get("running", 0))},
            {"id": "pending_hitl", "title": "Pending approvals", "count": int(hi.get("pending", 0))},
            {"id": "failed", "title": "Failed / error", "count": int(by_status.get("failed", 0) + by_status.get("error", 0))},
            {"id": "completed", "title": "Completed", "count": int(by_status.get("completed", 0) + by_status.get("done", 0))},
        ],
        "source": "omni_workflow_runs + human_interrupts aggregates",
    }


class OKRCreate(BaseModel):
    period_label: str = Field(..., max_length=64)
    title: str = Field(..., max_length=512)
    key_results: List[Dict[str, Any]] = Field(default_factory=list)
    status: str = Field(default="draft", pattern=r"^(draft|active|done|archived)$")


class OKRPatch(BaseModel):
    title: str | None = Field(None, max_length=512)
    key_results: List[Dict[str, Any]] | None = None
    status: str | None = Field(None, pattern=r"^(draft|active|done|archived)$")


@router.post("/okrs")
async def create_okr(
    body: OKRCreate,
    current_user: User = Depends(require_user("workflow:trigger:create")),
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    row = OmniOKR(
        id=str(uuid.uuid4()),
        tenant_id=str(current_user.tenant_id),
        period_label=body.period_label,
        title=body.title,
        key_results_json=body.key_results,
        status=body.status,
        owner_user_id=str(current_user.id),
    )
    db.add(row)
    await db.commit()
    await db.refresh(row)
    return {"id": row.id}


@router.get("/okrs")
async def list_okrs(
    period_label: str | None = None,
    current_user: User = Depends(require_user("workflow:trigger:create")),
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    stmt = select(OmniOKR).where(OmniOKR.tenant_id == str(current_user.tenant_id))
    if period_label:
        stmt = stmt.where(OmniOKR.period_label == period_label)
    stmt = stmt.order_by(OmniOKR.updated_at.desc())
    rows = (await db.execute(stmt)).scalars().all()
    return {
        "items": [
            {
                "id": r.id,
                "period_label": r.period_label,
                "title": r.title,
                "status": r.status,
                "updated_at": r.updated_at.isoformat() if r.updated_at else None,
            }
            for r in rows
        ]
    }


@router.get("/okrs/{okr_id}")
async def get_okr(
    okr_id: str,
    current_user: User = Depends(require_user("workflow:trigger:create")),
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    row = await db.get(OmniOKR, okr_id)
    if not row or row.tenant_id != str(current_user.tenant_id):
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Not found")
    return {
        "id": row.id,
        "period_label": row.period_label,
        "title": row.title,
        "key_results": row.key_results_json,
        "status": row.status,
        "owner_user_id": row.owner_user_id,
    }


@router.patch("/okrs/{okr_id}")
async def patch_okr(
    okr_id: str,
    body: OKRPatch,
    current_user: User = Depends(require_user("workflow:trigger:create")),
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    row = await db.get(OmniOKR, okr_id)
    if not row or row.tenant_id != str(current_user.tenant_id):
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Not found")
    if body.title is not None:
        row.title = body.title
    if body.key_results is not None:
        row.key_results_json = body.key_results
    if body.status is not None:
        row.status = body.status
    await db.commit()
    return {"id": row.id, "ok": True}
