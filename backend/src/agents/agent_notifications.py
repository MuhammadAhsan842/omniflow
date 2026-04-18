"""Smart in-app notifications for agent runs (OmniInAppNotification + OmniNotificationPref floor)."""

from __future__ import annotations

import logging
from typing import Any, Dict, Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.workflow.omni_models import OmniInAppNotification, OmniNotificationPref

logger = logging.getLogger(__name__)

_URG_RANK = {"low": 1, "normal": 2, "high": 3, "critical": 4}


async def notify_smart_in_app(
    session: AsyncSession,
    *,
    tenant_id: str,
    user_id: Optional[str],
    kind: str,
    title: str,
    body: str,
    ref: Optional[Dict[str, Any]] = None,
    urgency: str = "normal",
) -> bool:
    """
    Insert a tenant-scoped inbox row if urgency meets the user's min_urgency floor
    (strictest preference across OmniNotificationPref rows).
    """
    if not session or not user_id:
        return False
    try:
        stmt = select(OmniNotificationPref).where(
            OmniNotificationPref.tenant_id == tenant_id,
            OmniNotificationPref.user_id == user_id,
        )
        prefs = list((await session.execute(stmt)).scalars().all())
        floor = "low"
        if prefs:
            floor = max(
                (p.min_urgency for p in prefs),
                key=lambda u: _URG_RANK.get((u or "low").lower(), 1),
            )
        floor_l = (floor or "low").lower()
        urg_l = (urgency or "normal").lower()
        if _URG_RANK.get(urg_l, 2) < _URG_RANK.get(floor_l, 1):
            return False
        row = OmniInAppNotification(
            tenant_id=tenant_id,
            user_id=user_id,
            kind=kind[:32],
            title=title[:512],
            body=body[:16000],
            ref_json=ref,
        )
        session.add(row)
        await session.commit()
        return True
    except Exception as e:
        logger.debug("smart notify skipped: %s", e)
        try:
            await session.rollback()
        except Exception:
            pass
        return False
