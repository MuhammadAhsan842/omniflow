"""Notifications inbox, Gantt task feed, ML-style run-rate forecast."""

from __future__ import annotations

import uuid
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.auth.deps import require_user
from src.auth.models import User
from src.config import settings
from src.db.session import get_db
from src.workflow.forecast_util import forecast_series
from src.workflow.omni_models import OmniInAppNotification, OmniUserDeliveryPrefs, OmniWorkflowRun

router = APIRouter()


class DeliveryPrefsBody(BaseModel):
    email_mentions_enabled: bool | None = None
    sms_e164: str | None = Field(None, max_length=32)
    push_webhook_url: str | None = Field(None, max_length=4000)


@router.get("/delivery-prefs")
async def get_delivery_prefs(
    current_user: User = Depends(require_user("workflow:trigger:create")),
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    stmt = select(OmniUserDeliveryPrefs).where(
        OmniUserDeliveryPrefs.tenant_id == str(current_user.tenant_id),
        OmniUserDeliveryPrefs.user_id == str(current_user.id),
    )
    row = (await db.execute(stmt)).scalar_one_or_none()
    if not row:
        return {
            "email_mentions_enabled": True,
            "sms_e164": None,
            "push_webhook_url": None,
        }
    return {
        "email_mentions_enabled": row.email_mentions_enabled,
        "sms_e164": row.sms_e164,
        "push_webhook_url": row.push_webhook_url,
    }


@router.put("/delivery-prefs")
async def put_delivery_prefs(
    body: DeliveryPrefsBody,
    current_user: User = Depends(require_user("workflow:trigger:create")),
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    stmt = select(OmniUserDeliveryPrefs).where(
        OmniUserDeliveryPrefs.tenant_id == str(current_user.tenant_id),
        OmniUserDeliveryPrefs.user_id == str(current_user.id),
    )
    row = (await db.execute(stmt)).scalar_one_or_none()
    if not row:
        row = OmniUserDeliveryPrefs(
            id=str(uuid.uuid4()),
            tenant_id=str(current_user.tenant_id),
            user_id=str(current_user.id),
            email_mentions_enabled=body.email_mentions_enabled
            if body.email_mentions_enabled is not None
            else True,
            sms_e164=body.sms_e164,
            push_webhook_url=body.push_webhook_url,
        )
        db.add(row)
    else:
        if body.email_mentions_enabled is not None:
            row.email_mentions_enabled = body.email_mentions_enabled
        if body.sms_e164 is not None:
            row.sms_e164 = body.sms_e164.strip() or None
        if body.push_webhook_url is not None:
            row.push_webhook_url = body.push_webhook_url.strip() or None
    await db.commit()
    await db.refresh(row)
    return {
        "email_mentions_enabled": row.email_mentions_enabled,
        "sms_e164": row.sms_e164,
        "push_webhook_url": row.push_webhook_url,
    }


@router.get("/notifications")
async def list_my_notifications(
    unread_only: bool = False,
    limit: int = Query(50, ge=1, le=200),
    current_user: User = Depends(require_user("workflow:trigger:create")),
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    stmt = select(OmniInAppNotification).where(
        OmniInAppNotification.tenant_id == str(current_user.tenant_id),
        OmniInAppNotification.user_id == str(current_user.id),
    )
    if unread_only:
        stmt = stmt.where(OmniInAppNotification.read_at.is_(None))
    stmt = stmt.order_by(OmniInAppNotification.created_at.desc()).limit(limit)
    rows = (await db.execute(stmt)).scalars().all()
    return {
        "items": [
            {
                "id": r.id,
                "kind": r.kind,
                "title": r.title,
                "body": r.body[:2000],
                "read_at": r.read_at.isoformat() if r.read_at else None,
                "ref": r.ref_json,
                "created_at": r.created_at.isoformat() if r.created_at else None,
            }
            for r in rows
        ]
    }


@router.patch("/notifications/{notification_id}/read")
async def mark_notification_read(
    notification_id: str,
    current_user: User = Depends(require_user("workflow:trigger:create")),
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    row = await db.get(OmniInAppNotification, notification_id)
    if not row or row.tenant_id != str(current_user.tenant_id) or row.user_id != str(current_user.id):
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Not found")
    row.read_at = datetime.now(timezone.utc)
    await db.commit()
    return {"id": row.id, "ok": True}


@router.get("/gantt/tasks")
async def gantt_tasks(
    limit: int = Query(40, ge=1, le=200),
    current_user: User = Depends(require_user("workflow:trigger:create")),
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    """Recent workflow runs as timeline bars for Gantt UI."""
    stmt = (
        select(OmniWorkflowRun)
        .where(OmniWorkflowRun.tenant_id == str(current_user.tenant_id))
        .order_by(OmniWorkflowRun.updated_at.desc())
        .limit(limit)
    )
    rows = (await db.execute(stmt)).scalars().all()
    now = datetime.now(timezone.utc)
    tasks: List[Dict[str, Any]] = []
    for r in rows:
        start = r.created_at
        if start and start.tzinfo is None:
            start = start.replace(tzinfo=timezone.utc)
        end = r.completed_at or now
        if end.tzinfo is None:
            end = end.replace(tzinfo=timezone.utc)
        tasks.append(
            {
                "id": r.id,
                "name": f"Run {r.status}",
                "status": r.status,
                "start": start.isoformat() if start else None,
                "end": end.isoformat() if end else None,
                "definition_id": r.definition_id,
            }
        )
    return {"items": tasks}


@router.get("/predictive-forecast")
async def predictive_forecast(
    history_days: int = Query(21, ge=7, le=120),
    horizon_days: int = Query(7, ge=1, le=30),
    current_user: User = Depends(require_user("workflow:trigger:create")),
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    """Daily run counts → linear trend forecast (baseline 'ML' alerting signal)."""
    since = datetime.now(timezone.utc) - timedelta(days=history_days)
    tw = "sqlite" not in (settings.DATABASE_URL or "").lower()
    stmt = select(OmniWorkflowRun.created_at).where(
        OmniWorkflowRun.tenant_id == str(current_user.tenant_id)
    )
    if tw:
        stmt = stmt.where(OmniWorkflowRun.created_at >= since)
    res = await db.execute(stmt)
    daily: defaultdict[str, int] = defaultdict(int)
    for (ts,) in res.all():
        if ts is None:
            continue
        if ts.tzinfo is None:
            ts = ts.replace(tzinfo=timezone.utc)
        if not tw or ts >= since:
            d = ts.date().isoformat()
            daily[d] += 1
    fc = forecast_series(dict(daily), horizon_days=horizon_days)
    return {"tenant_id": str(current_user.tenant_id), **fc}
