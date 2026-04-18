"""Custom objects + document store (JSON records)."""

from __future__ import annotations

import uuid
from typing import Any, Dict, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.auth.deps import require_user
from src.auth.models import User
from src.db.session import get_db
from src.workflow.omni_models import OmniCustomRecord

router = APIRouter()


class CustomRecordCreate(BaseModel):
    record_kind: str = Field(..., pattern=r"^(document|custom_object)$")
    name: str = Field(..., min_length=1, max_length=256)
    payload: Dict[str, Any] = Field(default_factory=dict)
    content_preview: str | None = Field(None, max_length=8000)


class CustomRecordPatch(BaseModel):
    name: str | None = Field(None, max_length=256)
    payload: Dict[str, Any] | None = None
    content_preview: str | None = None


@router.post("/data/custom-records")
async def create_custom_record(
    body: CustomRecordCreate,
    current_user: User = Depends(require_user("workflow:trigger:create")),
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    row = OmniCustomRecord(
        id=str(uuid.uuid4()),
        tenant_id=str(current_user.tenant_id),
        record_kind=body.record_kind,
        name=body.name,
        payload_json=body.payload,
        content_preview=body.content_preview,
    )
    db.add(row)
    await db.commit()
    await db.refresh(row)
    return {"id": row.id}


@router.get("/data/custom-records")
async def list_custom_records(
    record_kind: Optional[str] = Query(None),
    q: str = "",
    limit: int = 50,
    current_user: User = Depends(require_user("workflow:trigger:create")),
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    if record_kind and record_kind not in ("document", "custom_object"):
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST,
            detail="record_kind must be document or custom_object",
        )
    stmt = select(OmniCustomRecord).where(
        OmniCustomRecord.tenant_id == str(current_user.tenant_id)
    )
    if record_kind:
        stmt = stmt.where(OmniCustomRecord.record_kind == record_kind)
    if q.strip():
        like = f"%{q.strip()[:200]}%"
        stmt = stmt.where(OmniCustomRecord.name.ilike(like))
    stmt = stmt.order_by(OmniCustomRecord.updated_at.desc()).limit(min(max(limit, 1), 200))
    rows = (await db.execute(stmt)).scalars().all()
    return {
        "items": [
            {
                "id": r.id,
                "record_kind": r.record_kind,
                "name": r.name,
                "updated_at": r.updated_at.isoformat() if r.updated_at else None,
            }
            for r in rows
        ]
    }


@router.get("/data/custom-records/{record_id}")
async def get_custom_record(
    record_id: str,
    current_user: User = Depends(require_user("workflow:trigger:create")),
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    row = await db.get(OmniCustomRecord, record_id)
    if not row or row.tenant_id != str(current_user.tenant_id):
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Not found")
    return {
        "id": row.id,
        "record_kind": row.record_kind,
        "name": row.name,
        "payload": row.payload_json,
        "content_preview": row.content_preview,
    }


@router.patch("/data/custom-records/{record_id}")
async def patch_custom_record(
    record_id: str,
    body: CustomRecordPatch,
    current_user: User = Depends(require_user("workflow:trigger:create")),
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    row = await db.get(OmniCustomRecord, record_id)
    if not row or row.tenant_id != str(current_user.tenant_id):
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Not found")
    if body.name is not None:
        row.name = body.name
    if body.payload is not None:
        row.payload_json = body.payload
    if body.content_preview is not None:
        row.content_preview = body.content_preview
    await db.commit()
    return {"id": row.id, "ok": True}
