"""Field mappings, sync jobs, and connector probes (extends bridge surface)."""

from __future__ import annotations

import time
import uuid
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.auth.deps import require_user
from src.auth.models import User
from src.db.session import get_db
from src.workflow.omni_models import OmniFieldMapping, OmniSyncJob

router = APIRouter()


class FieldMappingCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=256)
    source_system: str = Field(..., max_length=64)
    target_system: str = Field(..., max_length=64)
    entity_type: str = Field(..., max_length=128)
    rules: Dict[str, Any] = Field(..., description="e.g. {field_map: {...}, transforms: [...]}")


class FieldMappingPatch(BaseModel):
    name: str | None = None
    rules: Dict[str, Any] | None = None


@router.post("/field-mappings")
async def create_field_mapping(
    body: FieldMappingCreate,
    current_user: User = Depends(require_user("workflow:trigger:create")),
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    row = OmniFieldMapping(
        id=str(uuid.uuid4()),
        tenant_id=str(current_user.tenant_id),
        name=body.name,
        source_system=body.source_system,
        target_system=body.target_system,
        entity_type=body.entity_type,
        rules_json=body.rules,
    )
    db.add(row)
    await db.commit()
    await db.refresh(row)
    return {"id": row.id}


@router.get("/field-mappings")
async def list_field_mappings(
    current_user: User = Depends(require_user("workflow:trigger:create")),
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    stmt = (
        select(OmniFieldMapping)
        .where(OmniFieldMapping.tenant_id == str(current_user.tenant_id))
        .order_by(OmniFieldMapping.updated_at.desc())
    )
    rows = (await db.execute(stmt)).scalars().all()
    return {
        "items": [
            {
                "id": r.id,
                "name": r.name,
                "source_system": r.source_system,
                "target_system": r.target_system,
                "entity_type": r.entity_type,
            }
            for r in rows
        ]
    }


@router.patch("/field-mappings/{mapping_id}")
async def patch_field_mapping(
    mapping_id: str,
    body: FieldMappingPatch,
    current_user: User = Depends(require_user("workflow:trigger:create")),
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    row = await db.get(OmniFieldMapping, mapping_id)
    if not row or row.tenant_id != str(current_user.tenant_id):
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Not found")
    if body.name is not None:
        row.name = body.name
    if body.rules is not None:
        row.rules_json = body.rules
    await db.commit()
    return {"id": row.id, "ok": True}


class SyncJobCreate(BaseModel):
    integration_key: str = Field(..., max_length=64)
    direction: str = Field(..., pattern=r"^(pull|push|both)$")
    payload: Optional[Dict[str, Any]] = None


class SyncJobStatusBody(BaseModel):
    status: str = Field(..., pattern=r"^(queued|running|completed|failed)$")
    detail: str | None = None


@router.post("/sync-jobs")
async def enqueue_sync_job(
    body: SyncJobCreate,
    current_user: User = Depends(require_user("workflow:trigger:create")),
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    row = OmniSyncJob(
        id=str(uuid.uuid4()),
        tenant_id=str(current_user.tenant_id),
        integration_key=body.integration_key,
        direction=body.direction,
        status="queued",
        detail="Queued — worker consumes integration_key + direction.",
        payload_json=body.payload,
    )
    db.add(row)
    await db.commit()
    await db.refresh(row)
    return {"id": row.id, "status": row.status}


@router.get("/sync-jobs")
async def list_sync_jobs(
    limit: int = 50,
    current_user: User = Depends(require_user("workflow:trigger:create")),
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    stmt = (
        select(OmniSyncJob)
        .where(OmniSyncJob.tenant_id == str(current_user.tenant_id))
        .order_by(OmniSyncJob.updated_at.desc())
        .limit(min(max(limit, 1), 200))
    )
    rows = (await db.execute(stmt)).scalars().all()
    return {
        "items": [
            {
                "id": r.id,
                "integration_key": r.integration_key,
                "direction": r.direction,
                "status": r.status,
                "detail": r.detail,
                "updated_at": r.updated_at.isoformat() if r.updated_at else None,
            }
            for r in rows
        ]
    }


@router.patch("/sync-jobs/{job_id}")
async def update_sync_job_status(
    job_id: str,
    body: SyncJobStatusBody,
    current_user: User = Depends(require_user("workflow:trigger:create")),
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    """Simulate worker progress (production worker would use service token)."""
    row = await db.get(OmniSyncJob, job_id)
    if not row or row.tenant_id != str(current_user.tenant_id):
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Not found")
    row.status = body.status
    if body.detail is not None:
        row.detail = body.detail
    await db.commit()
    return {"id": row.id, "ok": True}


async def crm_provider_health_rows() -> List[Dict[str, Any]]:
    from src.agents.crm.registry import build_registry

    out: List[Dict[str, Any]] = []
    for p in build_registry():
        t0 = time.perf_counter()
        try:
            r = await p.call("health", {})
            ms = int((time.perf_counter() - t0) * 1000)
            out.append(
                {
                    "provider": p.provider_id,
                    "display_name": getattr(p, "display_name", p.provider_id),
                    "ok": bool(r.get("ok", True)),
                    "latency_ms": r.get("latency_ms", r.get("duration_ms", ms)),
                    "stub": r.get("stub"),
                }
            )
        except Exception as e:
            out.append(
                {
                    "provider": p.provider_id,
                    "ok": False,
                    "error": str(e)[:300],
                }
            )
    return out
