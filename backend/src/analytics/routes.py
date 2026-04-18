"""BI report definitions (persisted specs) — builder v1."""

from __future__ import annotations

import csv
import io
import uuid
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import JSONResponse, StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.agents.deps import require_agents_permission
from src.db.session import get_db
from src.workflow.omni_models import OmniBIReportDefinition, OmniReportDispatchLog, OmniReportSchedule
from src.workflow.process_mining import process_intelligence_snapshot

router = APIRouter()


class BIReportCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=256)
    description: str | None = Field(None, max_length=2000)
    spec: Dict[str, Any] = Field(
        ...,
        description="dimensions, metrics, filters, chart_type — validated client-side / v2 schema later.",
    )


class BIReportPatch(BaseModel):
    name: str | None = None
    description: str | None = None
    spec: Dict[str, Any] | None = None
    is_active: bool | None = None


@router.post("/bi/reports")
async def create_bi_report(
    body: BIReportCreate,
    current_user: dict = Depends(require_agents_permission("agents:graph:run")),
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    row = OmniBIReportDefinition(
        id=str(uuid.uuid4()),
        tenant_id=current_user["tenant_id"],
        name=body.name,
        description=body.description,
        spec_json=body.spec,
        is_active=True,
        created_by=current_user["user_id"],
    )
    db.add(row)
    await db.commit()
    await db.refresh(row)
    return {"id": row.id, "name": row.name}


@router.get("/bi/reports")
async def list_bi_reports(
    current_user: dict = Depends(require_agents_permission("agents:graph:run")),
    db: AsyncSession = Depends(get_db),
    active_only: bool = True,
) -> Dict[str, Any]:
    stmt = select(OmniBIReportDefinition).where(
        OmniBIReportDefinition.tenant_id == current_user["tenant_id"]
    )
    if active_only:
        stmt = stmt.where(OmniBIReportDefinition.is_active.is_(True))
    stmt = stmt.order_by(OmniBIReportDefinition.updated_at.desc())
    res = await db.execute(stmt)
    rows = res.scalars().all()
    return {
        "items": [
            {
                "id": r.id,
                "name": r.name,
                "description": r.description,
                "is_active": r.is_active,
                "updated_at": r.updated_at.isoformat() if r.updated_at else None,
            }
            for r in rows
        ]
    }


@router.get("/bi/reports/{report_id}")
async def get_bi_report(
    report_id: str,
    current_user: dict = Depends(require_agents_permission("agents:graph:run")),
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    row = await db.get(OmniBIReportDefinition, report_id)
    if not row or row.tenant_id != current_user["tenant_id"]:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Report not found")
    return {
        "id": row.id,
        "name": row.name,
        "description": row.description,
        "spec": row.spec_json,
        "is_active": row.is_active,
    }


@router.patch("/bi/reports/{report_id}")
async def patch_bi_report(
    report_id: str,
    body: BIReportPatch,
    current_user: dict = Depends(require_agents_permission("agents:graph:run")),
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    row = await db.get(OmniBIReportDefinition, report_id)
    if not row or row.tenant_id != current_user["tenant_id"]:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Report not found")
    if body.name is not None:
        row.name = body.name
    if body.description is not None:
        row.description = body.description
    if body.spec is not None:
        row.spec_json = body.spec
    if body.is_active is not None:
        row.is_active = body.is_active
    await db.commit()
    return {"id": row.id, "ok": True}


class ReportScheduleCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=256)
    cron: str = Field(default="0 9 * * 1", max_length=128)
    export_format: str = Field(default="csv", max_length=16)
    recipients: Optional[List[str]] = None
    definition_json: Optional[Dict[str, Any]] = None
    enabled: bool = True


class ReportSchedulePatch(BaseModel):
    name: str | None = None
    cron: str | None = None
    export_format: str | None = None
    recipients: Optional[List[str]] = None
    definition_json: Optional[Dict[str, Any]] = None
    enabled: bool | None = None


@router.post("/schedules")
async def create_schedule(
    body: ReportScheduleCreate,
    current_user: dict = Depends(require_agents_permission("agents:graph:run")),
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    row = OmniReportSchedule(
        id=str(uuid.uuid4()),
        tenant_id=current_user["tenant_id"],
        name=body.name,
        cron=body.cron,
        format=body.export_format,
        recipients=body.recipients,
        definition_json=body.definition_json,
        enabled=body.enabled,
    )
    db.add(row)
    await db.commit()
    await db.refresh(row)
    return {"id": row.id, "name": row.name}


@router.get("/schedules")
async def list_schedules(
    current_user: dict = Depends(require_agents_permission("agents:graph:run")),
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    stmt = (
        select(OmniReportSchedule)
        .where(OmniReportSchedule.tenant_id == current_user["tenant_id"])
        .order_by(OmniReportSchedule.updated_at.desc())
    )
    res = await db.execute(stmt)
    rows = res.scalars().all()
    return {
        "items": [
            {
                "id": r.id,
                "name": r.name,
                "cron": r.cron,
                "export_format": r.format,
                "enabled": r.enabled,
                "updated_at": r.updated_at.isoformat() if r.updated_at else None,
            }
            for r in rows
        ]
    }


@router.patch("/schedules/{schedule_id}")
async def patch_schedule(
    schedule_id: str,
    body: ReportSchedulePatch,
    current_user: dict = Depends(require_agents_permission("agents:graph:run")),
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    row = await db.get(OmniReportSchedule, schedule_id)
    if not row or row.tenant_id != current_user["tenant_id"]:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Schedule not found")
    if body.name is not None:
        row.name = body.name
    if body.cron is not None:
        row.cron = body.cron
    if body.export_format is not None:
        row.format = body.export_format
    if body.recipients is not None:
        row.recipients = body.recipients
    if body.definition_json is not None:
        row.definition_json = body.definition_json
    if body.enabled is not None:
        row.enabled = body.enabled
    await db.commit()
    return {"id": row.id, "ok": True}


def _failure_rate(snap: Dict[str, Any]) -> float:
    r = snap.get("omni_workflow_runs") or {}
    tot = int(r.get("total_in_window") or 0)
    by = r.get("by_status") or {}
    failed = int(by.get("failed", 0)) + int(by.get("error", 0))
    return failed / max(1, tot)


@router.get("/benchmark/compare")
async def benchmark_compare(
    window_a: int = Query(7, ge=1, le=365),
    window_b: int = Query(30, ge=1, le=365),
    current_user: dict = Depends(require_agents_permission("agents:graph:run")),
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    """Side-by-side process snapshots for two windows (executive benchmark cards)."""
    tid = current_user["tenant_id"]
    snap_a = await process_intelligence_snapshot(db, tenant_id=tid, window_days=window_a)
    snap_b = await process_intelligence_snapshot(db, tenant_id=tid, window_days=window_b)
    return {
        "window_a_days": window_a,
        "window_b_days": window_b,
        "failure_rate": {
            "window_a": round(_failure_rate(snap_a), 4),
            "window_b": round(_failure_rate(snap_b), 4),
        },
        "sla_events": {
            "window_a": snap_a.get("sla_events_in_window"),
            "window_b": snap_b.get("sla_events_in_window"),
        },
        "snapshots": {"a": snap_a, "b": snap_b},
    }


@router.get("/bi/reports/{report_id}/export")
async def export_bi_report(
    report_id: str,
    export_format: str = Query("csv", pattern=r"^(csv|json)$"),
    window_days: int = Query(30, ge=1, le=365),
    current_user: dict = Depends(require_agents_permission("agents:graph:run")),
    db: AsyncSession = Depends(get_db),
) -> Any:
    row = await db.get(OmniBIReportDefinition, report_id)
    if not row or row.tenant_id != current_user["tenant_id"]:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Report not found")
    snap = await process_intelligence_snapshot(
        db, tenant_id=current_user["tenant_id"], window_days=window_days
    )
    if export_format == "json":
        return JSONResponse(
            {"report_id": row.id, "name": row.name, "spec": row.spec_json, "data": snap}
        )
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["#", row.name])
    w.writerow(["metric", "value"])
    rb = snap.get("omni_workflow_runs") or {}
    w.writerow(["total_runs_in_window", rb.get("total_in_window")])
    for k, v in sorted((rb.get("by_status") or {}).items()):
        w.writerow([f"runs_{k}", v])
    w.writerow(["sla_events", snap.get("sla_events_in_window")])
    hi = (snap.get("human_interrupts") or {}).get("by_status") or {}
    for k, v in sorted(hi.items()):
        w.writerow([f"interrupts_{k}", v])
    body = buf.getvalue()
    return StreamingResponse(
        iter([body]),
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="{report_id}.csv"'},
    )


@router.get("/schedules/{schedule_id}/dispatches")
async def list_schedule_dispatches(
    schedule_id: str,
    limit: int = Query(30, ge=1, le=100),
    current_user: dict = Depends(require_agents_permission("agents:graph:run")),
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    stmt = (
        select(OmniReportDispatchLog)
        .where(
            OmniReportDispatchLog.tenant_id == current_user["tenant_id"],
            OmniReportDispatchLog.schedule_id == schedule_id,
        )
        .order_by(OmniReportDispatchLog.created_at.desc())
        .limit(limit)
    )
    rows = (await db.execute(stmt)).scalars().all()
    return {
        "items": [
            {
                "id": r.id,
                "status": r.status,
                "detail": r.detail,
                "created_at": r.created_at.isoformat() if r.created_at else None,
            }
            for r in rows
        ]
    }


@router.get("/export/connectors")
async def export_connectors_catalog(
    _: dict = Depends(require_agents_permission("agents:graph:run")),
) -> Dict[str, Any]:
    """Google Sheets / Excel Online need OAuth apps; CSV+JSON download is live."""
    return {
        "google_sheets": {
            "status": "oauth_ready",
            "authorize": "GET /api/v1/analytics/oauth/google/start-url",
            "callback": "GET /api/v1/analytics/oauth/google/callback",
            "append": "POST /api/v1/analytics/oauth/google/append-sheet",
        },
        "microsoft_excel_online": {
            "status": "oauth_ready",
            "authorize": "GET /api/v1/analytics/oauth/microsoft/start-url",
            "callback": "GET /api/v1/analytics/oauth/microsoft/callback",
        },
        "oauth_status": "GET /api/v1/analytics/oauth/status",
        "file_download": "GET /api/v1/analytics/bi/reports/{id}/export?export_format=csv|json",
    }


@router.get("/bi/builder/schema")
async def bi_builder_schema(
    _: dict = Depends(require_agents_permission("agents:graph:run")),
) -> Dict[str, Any]:
    """Hints for UI builder — maps to NL allowlist + process mining tables."""
    return {
        "dimensions": ["tenant_id", "status", "slug", "version"],
        "metrics": ["count_runs", "count_interrupts", "sla_events"],
        "data_sources": [
            "omni_workflow_runs",
            "human_interrupts",
            "omni_workflow_definitions",
            "omni_sla_events",
        ],
        "export": ["csv", "json"],
        "schedules_api": "/api/v1/analytics/schedules",
        "export_bi": "GET /api/v1/analytics/bi/reports/{id}/export",
        "benchmark": "GET /api/v1/analytics/benchmark/compare",
        "export_connectors": "GET /api/v1/analytics/export/connectors",
    }
