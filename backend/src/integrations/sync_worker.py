"""Consume OmniSyncJob rows via Integration classes (real sync_worker)."""

from __future__ import annotations

import asyncio
import json
import logging
from typing import Any, Dict, List

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.config import settings
from src.db.session import async_session
from src.integrations.service import INTEGRATIONS, Integration
from src.workflow.omni_models import OmniSyncJob

logger = logging.getLogger(__name__)


def _default_api_key(integration_key: str) -> str:
    k = integration_key.lower().strip()
    m: Dict[str, str] = {
        "bamboohr": getattr(settings, "BAMBOOHR_API_KEY", "") or "",
        "quickbooks": getattr(settings, "QUICKBOOKS_CLIENT_SECRET", "") or "demo-qb",
        "salesforce": getattr(settings, "SALESFORCE_CLIENT_SECRET", "") or "",
        "stripe": getattr(settings, "STRIPE_API_KEY", "") or "",
        "slack": getattr(settings, "SLACK_BOT_TOKEN", "") or "",
        "google_ads": getattr(settings, "GOOGLE_ADS_DEVELOPER_TOKEN", "") or "",
        "mailchimp": getattr(settings, "MAILCHIMP_API_KEY", "") or "",
        "docusign": getattr(settings, "DOCUSIGN_CLIENT_ID", "") or "",
    }
    return m.get(k, "") or "demo-integration-key"


async def _run_one_job(session: AsyncSession, job_id: str) -> None:
    job = await session.get(OmniSyncJob, job_id)
    if not job or job.status != "running":
        return
    payload = job.payload_json or {}
    api_key = (payload.get("api_key") or "").strip() or _default_api_key(job.integration_key)
    iclass = INTEGRATIONS.get(job.integration_key)
    if not iclass:
        job.status = "failed"
        job.detail = f"unknown integration_key: {job.integration_key}"
        await session.commit()
        return
    try:
        integ: Integration = iclass(api_key, job.tenant_id)
        if not await integ.authenticate():
            job.status = "failed"
            job.detail = "authenticate() returned False"
            await session.commit()
            return
        if job.direction in ("pull", "both"):
            result = await integ.sync_data()
        else:
            result = {"note": "push direction — adapter-specific ops not invoked in v1 worker"}
        job.status = "completed"
        job.detail = json.dumps(result, default=str)[:8000]
    except Exception as e:
        logger.exception("sync job %s", job_id)
        job.status = "failed"
        job.detail = str(e)[:4000]
    await session.commit()


async def process_sync_jobs_once(limit: int = 5) -> int:
    processed = 0
    ids: List[str] = []
    async with async_session() as session:
        res = await session.execute(
            select(OmniSyncJob)
            .where(OmniSyncJob.status == "queued")
            .order_by(OmniSyncJob.created_at.asc())
            .limit(limit)
        )
        jobs = list(res.scalars().all())
        for j in jobs:
            j.status = "running"
            ids.append(j.id)
        await session.commit()

    for jid in ids:
        async with async_session() as session:
            await _run_one_job(session, jid)
            processed += 1
    return processed


async def sync_worker_loop(stop: asyncio.Event) -> None:
    interval = max(20, int(getattr(settings, "OMNI_SYNC_TICK_SECONDS", 45)))
    while not stop.is_set():
        try:
            if getattr(settings, "OMNI_SYNC_WORKER_ENABLED", True):
                n = await process_sync_jobs_once()
                if n:
                    logger.info("Sync worker completed %s job(s)", n)
        except Exception as e:
            logger.error("sync worker iteration: %s", e)
        try:
            await asyncio.wait_for(stop.wait(), timeout=interval)
        except asyncio.TimeoutError:
            continue
