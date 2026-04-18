"""Background ticks for omni_report_schedules — writes dispatch logs + updates last_fired_at."""

from __future__ import annotations

import asyncio
import logging
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Tuple

from croniter import CroniterBadCronError, croniter
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.config import settings
from src.db.session import async_session
from src.workflow.omni_models import OmniReportDispatchLog, OmniReportSchedule
from src.workflow.process_mining import process_intelligence_snapshot

logger = logging.getLogger(__name__)


def _as_utc(dt: datetime | None) -> datetime | None:
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt


async def _push_recipient_webhooks(recipients: Any, payload: Dict[str, Any]) -> None:
    if not recipients:
        return
    urls: List[str] = []
    if isinstance(recipients, list):
        for r in recipients:
            if isinstance(r, str) and r.startswith("http"):
                urls.append(r)
            elif isinstance(r, dict):
                u = r.get("url") or r.get("webhook_url")
                if isinstance(u, str) and u.startswith("http"):
                    urls.append(u)
    if not urls:
        return
    try:
        import httpx
    except ImportError:
        logger.warning("httpx missing — skipping webhook push")
        return
    try:
        async with httpx.AsyncClient(timeout=20.0) as client:
            for url in urls:
                try:
                    await client.post(url, json=payload)
                except Exception as e:
                    logger.warning("schedule webhook %s: %s", url[:80], e)
    except Exception as e:
        logger.warning("webhook client: %s", e)


async def _dispatch_one(session: AsyncSession, row: OmniReportSchedule) -> Dict[str, Any]:
    """Build a snapshot payload for the tenant (BI / mailer / webhooks)."""
    snap = await process_intelligence_snapshot(
        session, tenant_id=row.tenant_id, window_days=30
    )
    payload: Dict[str, Any] = {
        "schedule_name": row.name,
        "export_format": row.format,
        "snapshot": snap,
    }
    log = OmniReportDispatchLog(
        id=str(uuid.uuid4()),
        tenant_id=row.tenant_id,
        schedule_id=row.id,
        status="dispatched",
        detail="Schedule tick — webhook push attempted when recipients include URLs.",
        payload_json=payload,
    )
    session.add(log)
    row.last_fired_at = datetime.now(timezone.utc)
    return payload


async def tick_report_schedules_once() -> int:
    """Returns number of schedules fired this tick."""
    fired = 0
    now = datetime.now(timezone.utc)
    pending_push: List[Tuple[Any, Dict[str, Any]]] = []
    async with async_session() as session:
        try:
            res = await session.execute(
                select(OmniReportSchedule).where(OmniReportSchedule.enabled.is_(True))
            )
            rows = list(res.scalars().all())
            for row in rows:
                try:
                    base = _as_utc(row.last_fired_at) or _as_utc(row.created_at) or now
                    itr = croniter(row.cron, base)
                    nxt = itr.get_next(datetime)
                    nxt = _as_utc(nxt) or now
                    if nxt > now:
                        continue
                    payload = await _dispatch_one(session, row)
                    pending_push.append((row.recipients, payload))
                    fired += 1
                except CroniterBadCronError as e:
                    logger.warning("bad cron for schedule %s: %s", row.id, e)
                    session.add(
                        OmniReportDispatchLog(
                            id=str(uuid.uuid4()),
                            tenant_id=row.tenant_id,
                            schedule_id=row.id,
                            status="error",
                            detail=f"Invalid cron: {e}",
                            payload_json=None,
                        )
                    )
                except Exception as e:
                    logger.exception("schedule tick failed %s", row.id)
                    session.add(
                        OmniReportDispatchLog(
                            id=str(uuid.uuid4()),
                            tenant_id=row.tenant_id,
                            schedule_id=row.id,
                            status="error",
                            detail=str(e)[:2000],
                            payload_json=None,
                        )
                    )
            await session.commit()
        except Exception:
            await session.rollback()
            logger.exception("schedule tick batch failed")
            raise
    for rec, payload in pending_push:
        await _push_recipient_webhooks(rec, payload)
    return fired


async def schedule_worker_loop(stop: asyncio.Event) -> None:
    interval = max(30, int(getattr(settings, "OMNI_SCHEDULE_TICK_SECONDS", 120)))
    while not stop.is_set():
        try:
            if getattr(settings, "OMNI_SCHEDULE_WORKER_ENABLED", True):
                n = await tick_report_schedules_once()
                if n:
                    logger.info("Report schedule worker fired %s schedule(s)", n)
        except Exception as e:
            logger.error("schedule worker iteration error: %s", e)
        try:
            await asyncio.wait_for(stop.wait(), timeout=interval)
        except asyncio.TimeoutError:
            continue
