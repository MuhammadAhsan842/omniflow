"""Omni platform API: versioned workflows, SLA, comments, entity links, copilot, analytics."""

from __future__ import annotations

import asyncio
import uuid
from typing import Any, Dict, List

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import and_, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.auth.deps import require_omni_user
from src.auth.models import User
from src.db.session import get_db
from src.agents.nl_query_engine import execute_nl_query
from src.workflow.anomaly_intel import run_anomaly_scan
from src.workflow.omni_search import global_omni_search
from src.workflow.omni_copilot import (
    draft_workflow_from_description,
    meeting_notes_to_actions,
    summarize_text,
)
from src.workflow.omni_dsl import (
    AnomalyScanRequest,
    CopilotDraftRequest,
    MeetingNotesRequest,
    NLQueryRequest,
    SummarizeRequest,
    WorkflowGraph,
)
from src.workflow.wait_event_bus import signal_external_event
from src.workflow.omni_models import (
    OmniLineageEdge,
    OmniReportSchedule,
    OmniWorkflowDefinition,
    OmniWorkflowRun,
)
from src.workflow.mention_delivery import schedule_mention_deliveries
from src.workflow.omni_service import (
    add_comment,
    append_lineage,
    get_active_definition,
    list_definition_versions,
    publish_definition,
    rollback_definition,
    run_workflow,
    upsert_entity_link,
)
router = APIRouter()


@router.get("/definitions/catalog")
async def list_active_omni_definitions(
    current_user: User = Depends(require_omni_user("workflow:trigger:create")),
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    """Active Omni DSL definitions per slug (versioned workflow graphs)."""
    stmt = (
        select(OmniWorkflowDefinition)
        .where(
            and_(
                OmniWorkflowDefinition.tenant_id == str(current_user.tenant_id),
                OmniWorkflowDefinition.is_active.is_(True),
            )
        )
        .order_by(OmniWorkflowDefinition.slug.asc())
    )
    res = await db.execute(stmt)
    rows = res.scalars().all()
    return {
        "items": [
            {
                "id": r.id,
                "slug": r.slug,
                "version": r.version,
                "changelog": r.changelog,
                "created_at": r.created_at.isoformat() if r.created_at else None,
            }
            for r in rows
        ]
    }


class PublishBody(BaseModel):
    dsl: Dict[str, Any]
    changelog: str | None = None


class RunBody(BaseModel):
    input: Dict[str, Any] = Field(default_factory=dict)


class SignalBody(BaseModel):
    event_key: str = Field(..., min_length=1, max_length=256)


class CommentBody(BaseModel):
    context_type: str = Field(..., pattern=r"^(workflow_run|workflow_def|record)$")
    context_id: str
    body: str = Field(..., min_length=1, max_length=16000)
    mention_user_ids: List[str] = Field(default_factory=list)
    urgency: str = Field(default="normal", pattern=r"^(low|normal|high|urgent)$")


class EntityLinkBody(BaseModel):
    canonical_type: str
    canonical_id: str
    system: str
    external_type: str
    external_id: str
    meta: Dict[str, Any] | None = None


class LineageBody(BaseModel):
    run_id: str | None = None
    source_system: str
    source_ref: str
    target_system: str
    target_ref: str
    transform: str | None = None


@router.post("/definitions/{slug}")
async def publish_workflow_definition(
    slug: str,
    body: PublishBody,
    current_user: User = Depends(require_omni_user("workflow:trigger:create")),
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    WorkflowGraph.model_validate(body.dsl)
    row = await publish_definition(
        db,
        tenant_id=str(current_user.tenant_id),
        slug=slug,
        dsl=body.dsl,
        changelog=body.changelog,
        created_by=str(current_user.id),
    )
    await db.commit()
    return {"id": row.id, "slug": slug, "version": row.version, "is_active": row.is_active}


@router.get("/definitions/{slug}/versions")
async def list_versions(
    slug: str,
    current_user: User = Depends(require_omni_user("workflow:trigger:create")),
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    rows = await list_definition_versions(db, tenant_id=str(current_user.tenant_id), slug=slug)
    return {
        "items": [
            {
                "id": r.id,
                "version": r.version,
                "is_active": r.is_active,
                "changelog": r.changelog,
                "created_at": r.created_at.isoformat() if r.created_at else None,
            }
            for r in rows
        ]
    }


@router.post("/definitions/{slug}/rollback/{version}")
async def rollback_version(
    slug: str,
    version: int,
    current_user: User = Depends(require_omni_user("workflow:trigger:create")),
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    row = await rollback_definition(
        db, tenant_id=str(current_user.tenant_id), slug=slug, target_version=version
    )
    if not row:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Version not found")
    await db.commit()
    return {"slug": slug, "active_version": row.version, "definition_id": row.id}


@router.post("/runs/{slug}")
async def execute_workflow(
    slug: str,
    body: RunBody,
    current_user: User = Depends(require_omni_user("workflow:trigger:create")),
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    dfn = await get_active_definition(db, tenant_id=str(current_user.tenant_id), slug=slug)
    if not dfn:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="No active definition for slug")
    run = await run_workflow(
        db,
        tenant_id=str(current_user.tenant_id),
        definition=dfn,
        input_data=body.input,
        user_id=str(current_user.id),
    )
    await db.commit()
    return {
        "run_id": run.id,
        "status": run.status,
        "state": run.state_json,
        "trace": run.trace_json,
        "error": run.error_message,
    }


@router.get("/runs/detail/{run_id}")
async def get_run(
    run_id: str,
    current_user: User = Depends(require_omni_user("workflow:trigger:create")),
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    run = await db.get(OmniWorkflowRun, run_id)
    if not run or run.tenant_id != str(current_user.tenant_id):
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Run not found")
    return {
        "run_id": run.id,
        "definition_id": run.definition_id,
        "status": run.status,
        "state": run.state_json,
        "trace": run.trace_json,
        "error": run.error_message,
    }


@router.post("/events/signal")
async def signal_event(
    body: SignalBody,
    current_user: User = Depends(require_omni_user("workflow:trigger:create")),
) -> Dict[str, bool]:
    await signal_external_event(str(current_user.tenant_id), body.event_key)
    return {"ok": True}


@router.post("/comments")
async def post_comment(
    body: CommentBody,
    current_user: User = Depends(require_omni_user("workflow:trigger:create")),
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    c = await add_comment(
        db,
        tenant_id=str(current_user.tenant_id),
        context_type=body.context_type,
        context_id=body.context_id,
        author_id=str(current_user.id),
        body=body.body,
        mention_user_ids=body.mention_user_ids,
        urgency=body.urgency,
    )
    await db.commit()
    if body.mention_user_ids:
        ref = {
            "comment_id": c.id,
            "thread_id": c.thread_id,
            "context_type": body.context_type,
            "context_id": body.context_id,
            "author_id": str(current_user.id),
            "urgency": body.urgency,
        }
        asyncio.create_task(
            schedule_mention_deliveries(
                tenant_id=str(current_user.tenant_id),
                author_id=str(current_user.id),
                mention_user_ids=body.mention_user_ids,
                body=body.body,
                ref=ref,
            )
        )
    return {"comment_id": c.id, "thread_id": c.thread_id}


@router.post("/data/entity-links")
async def create_entity_link(
    body: EntityLinkBody,
    current_user: User = Depends(require_omni_user("workflow:trigger:create")),
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    link = await upsert_entity_link(
        db,
        tenant_id=str(current_user.tenant_id),
        canonical_type=body.canonical_type,
        canonical_id=body.canonical_id,
        system=body.system,
        external_type=body.external_type,
        external_id=body.external_id,
        meta=body.meta,
    )
    await db.commit()
    return {"id": link.id}


@router.post("/data/lineage")
async def create_lineage(
    body: LineageBody,
    current_user: User = Depends(require_omni_user("workflow:trigger:create")),
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    edge = await append_lineage(
        db,
        tenant_id=str(current_user.tenant_id),
        run_id=body.run_id,
        source_system=body.source_system,
        source_ref=body.source_ref,
        target_system=body.target_system,
        target_ref=body.target_ref,
        transform=body.transform,
        actor_id=str(current_user.id),
    )
    await db.commit()
    return {"id": edge.id}


# --- Copilot ---


@router.post("/copilot/draft-workflow")
async def copilot_draft(
    body: CopilotDraftRequest,
    _: User = Depends(require_omni_user("workflow:trigger:create")),
) -> Dict[str, Any]:
    dsl = await draft_workflow_from_description(body.description)
    try:
        WorkflowGraph.model_validate(dsl)
    except Exception as e:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail=str(e)) from e
    return {"dsl": dsl, "note": "Review and publish via POST /omni/definitions/{slug}"}


@router.post("/copilot/summarize")
async def copilot_summarize(
    body: SummarizeRequest,
    _: User = Depends(require_omni_user("workflow:trigger:create")),
) -> Dict[str, Any]:
    raw = body.raw_text or ""
    bullets = await summarize_text(body.subject_type, raw)
    return {"bullets": bullets}


@router.post("/copilot/meeting-notes")
async def copilot_meeting(
    body: MeetingNotesRequest,
    _: User = Depends(require_omni_user("workflow:trigger:create")),
) -> Dict[str, Any]:
    actions = await meeting_notes_to_actions(body.text)
    return {"action_items": actions}


@router.post("/copilot/nl-query")
async def copilot_nl(
    body: NLQueryRequest,
    current_user: User = Depends(require_omni_user("workflow:trigger:create")),
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    return await execute_nl_query(
        db,
        tenant_id=str(current_user.tenant_id),
        question=body.query,
    )


@router.post("/copilot/anomaly-scan")
async def copilot_anomaly(
    body: AnomalyScanRequest,
    current_user: User = Depends(require_omni_user("workflow:trigger:create")),
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    return await run_anomaly_scan(
        db,
        tenant_id=str(current_user.tenant_id),
        scope=body.scope,
        window_days=body.window_days,
    )


# --- Analytics (structured stubs; wire BI later) ---


@router.get("/analytics/report-templates")
async def report_templates(
    _: User = Depends(require_omni_user("workflow:trigger:create")),
) -> Dict[str, Any]:
    return {
        "templates": [
            {"id": "kpi_unified", "name": "Cross-system KPI snapshot", "formats": ["csv", "pdf"]},
            {"id": "pipeline_health", "name": "Pipeline + hiring funnel", "formats": ["csv"]},
        ],
        "bi_builder": {
            "schema": "GET /api/v1/analytics/bi/builder/schema",
            "reports_crud": "/api/v1/analytics/bi/reports",
        },
        "export": {
            "excel_google_sheets": "planned_connector",
            "schedule": "POST /api/v1/omni/analytics/schedules (persisted) or /api/v1/analytics/schedules",
        },
    }


class ScheduleStub(BaseModel):
    name: str
    cron: str = "0 9 * * 1"
    format: str = "csv"


@router.post("/analytics/schedules")
async def create_report_schedule(
    body: ScheduleStub,
    current_user: User = Depends(require_omni_user("workflow:trigger:create")),
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    row = OmniReportSchedule(
        id=str(uuid.uuid4()),
        tenant_id=str(current_user.tenant_id),
        name=body.name,
        cron=body.cron,
        format=body.format,
        recipients=None,
        definition_json=None,
        enabled=True,
    )
    db.add(row)
    await db.commit()
    await db.refresh(row)
    return {
        "status": "persisted",
        "id": row.id,
        "name": row.name,
        "cron": row.cron,
        "format": row.format,
        "detail": "Background worker for cron dispatch is separate; rows are durable.",
    }


# --- Process intelligence → use GET /api/v1/process-intelligence/overview ---


@router.get("/data/search")
async def global_search(
    q: str = "",
    limit: int = 20,
    current_user: User = Depends(require_omni_user("workflow:trigger:create")),
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    return await global_omni_search(
        db,
        tenant_id=str(current_user.tenant_id),
        query=q,
        limit=limit,
    )


@router.get("/data/lineage/{edge_id}")
async def get_lineage_edge(
    edge_id: str,
    current_user: User = Depends(require_omni_user("workflow:trigger:create")),
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    row = await db.get(OmniLineageEdge, edge_id)
    if not row or row.tenant_id != str(current_user.tenant_id):
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Not found")
    return {
        "id": row.id,
        "run_id": row.run_id,
        "source_system": row.source_system,
        "source_ref": row.source_ref,
        "target_system": row.target_system,
        "target_ref": row.target_ref,
        "transform": row.transform,
    }
