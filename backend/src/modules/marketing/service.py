"""Marketing module business logic — powers the MarketFlow surface."""

import logging
import uuid as uuid_module
from datetime import datetime
from typing import Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.db.base import Base
from src.modules.marketing.models import Campaign, CampaignMetrics, Audience, Email
from src.events.producer import publish_event, EventType

logger = logging.getLogger(__name__)

_MARKETING_TABLES = [
    Campaign.__table__,
    CampaignMetrics.__table__,
    Audience.__table__,
    Email.__table__,
]

_CAMPAIGN_STATUSES = ("draft", "scheduled", "active", "paused", "completed", "cancelled")

_EMPTY_MARKETING_METRICS = {
    "total_campaigns": 0,
    "active_campaigns": 0,
    "total_budget": 0.0,
    "total_spend": 0.0,
    "total_impressions": 0,
    "total_clicks": 0,
    "total_conversions": 0,
    "avg_ctr": 0.0,
    "blended_roi": 0.0,
    "status_breakdown": {s: 0 for s in _CAMPAIGN_STATUSES},
}


async def ensure_marketing_tables(engine) -> None:
    """Create the marketing tables if they do not exist (idempotent)."""
    async with engine.begin() as conn:
        await conn.run_sync(lambda sc: Base.metadata.create_all(sc, tables=_MARKETING_TABLES))


async def _safe_publish(**kwargs) -> None:
    try:
        await publish_event(**kwargs)
    except Exception as exc:
        logger.debug("marketing event publish skipped: %s", exc)


class MarketingService:
    """Marketing campaign business logic."""

    @staticmethod
    async def list_campaigns(tenant_id: str, db: AsyncSession) -> list[Campaign]:
        stmt = (
            select(Campaign)
            .where(Campaign.tenant_id == tenant_id)
            .order_by(Campaign.created_at.desc())
        )
        result = await db.execute(stmt)
        return list(result.scalars().all())

    @staticmethod
    async def create_campaign(
        tenant_id: str,
        name: str,
        campaign_type: str,
        budget: float,
        channels: list,
        created_by: str,
        db: AsyncSession,
        description: Optional[str] = None,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None,
    ) -> Campaign:
        campaign = Campaign(
            id=str(uuid_module.uuid4()),
            tenant_id=tenant_id,
            name=name,
            description=description,
            campaign_type=campaign_type,
            status="draft",
            start_date=start_date or datetime.utcnow(),
            end_date=end_date or datetime.utcnow(),
            budget=float(budget),
            currency="USD",
            created_by=created_by,
            channels=channels or [],
            target_audience={},
        )
        db.add(campaign)
        await db.flush()
        await _safe_publish(
            event_type=EventType.AGENT_DECISION,
            tenant_id=tenant_id,
            user_id=created_by,
            data={"action": "campaign_created", "campaign_id": campaign.id, "budget": budget},
        )
        return campaign

    @staticmethod
    async def update_status(
        campaign_id: str, status: str, actor_id: str, db: AsyncSession
    ) -> Campaign:
        campaign = await db.get(Campaign, campaign_id)
        if campaign is None:
            raise ValueError(f"Campaign {campaign_id} not found")
        campaign.status = status
        await db.flush()
        await _safe_publish(
            event_type=EventType.AGENT_DECISION,
            tenant_id=campaign.tenant_id,
            user_id=actor_id,
            data={"action": "campaign_status_changed", "campaign_id": campaign_id, "status": status},
        )
        return campaign

    @staticmethod
    async def _metrics_for_campaign(campaign_id: str, db: AsyncSession) -> dict:
        stmt = select(CampaignMetrics).where(CampaignMetrics.campaign_id == campaign_id)
        rows = list((await db.execute(stmt)).scalars().all())
        impressions = sum(int(r.impressions or 0) for r in rows)
        clicks = sum(int(r.clicks or 0) for r in rows)
        conversions = sum(int(r.conversions or 0) for r in rows)
        spend = sum(float(r.spend or 0.0) for r in rows)
        revenue = sum(float(r.revenue or 0.0) for r in rows)
        return {
            "impressions": impressions,
            "clicks": clicks,
            "conversions": conversions,
            "spend": round(spend, 2),
            "revenue": round(revenue, 2),
            "ctr": round((clicks / impressions) * 100, 2) if impressions else 0.0,
            "roi": round(((revenue - spend) / spend) * 100, 1) if spend else 0.0,
        }

    @staticmethod
    async def list_campaign_performance(tenant_id: str, db: AsyncSession) -> list[dict]:
        """Campaigns with their rolled-up performance metrics."""
        campaigns = await MarketingService.list_campaigns(tenant_id, db)
        out: list[dict] = []
        for c in campaigns:
            perf = await MarketingService._metrics_for_campaign(c.id, db)
            out.append(
                {
                    "id": c.id,
                    "name": c.name,
                    "description": c.description,
                    "campaign_type": c.campaign_type,
                    "status": c.status,
                    "budget": float(c.budget or 0.0),
                    "currency": c.currency,
                    "channels": c.channels or [],
                    "start_date": c.start_date.isoformat() if c.start_date else None,
                    "end_date": c.end_date.isoformat() if c.end_date else None,
                    "created_at": c.created_at.isoformat() if c.created_at else None,
                    "performance": perf,
                }
            )
        return out

    @staticmethod
    async def list_audiences(tenant_id: str, db: AsyncSession) -> list[Audience]:
        stmt = select(Audience).where(Audience.tenant_id == tenant_id).order_by(
            Audience.created_at.desc()
        )
        result = await db.execute(stmt)
        return list(result.scalars().all())

    @staticmethod
    async def list_emails(tenant_id: str, db: AsyncSession) -> list[Email]:
        stmt = select(Email).where(Email.tenant_id == tenant_id).order_by(Email.created_at.desc())
        result = await db.execute(stmt)
        return list(result.scalars().all())

    @staticmethod
    async def get_marketing_metrics(tenant_id: str, db: AsyncSession) -> dict:
        """Tenant-wide marketing aggregate — the numbers MarketFlow shows up top."""
        try:
            campaigns = await MarketingService.list_campaigns(tenant_id, db)
            status_breakdown = {s: 0 for s in _CAMPAIGN_STATUSES}
            total_budget = 0.0
            for c in campaigns:
                status_breakdown[(c.status or "draft")] = (
                    status_breakdown.get(c.status or "draft", 0) + 1
                )
                total_budget += float(c.budget or 0.0)

            mstmt = select(CampaignMetrics).join(
                Campaign, Campaign.id == CampaignMetrics.campaign_id
            ).where(Campaign.tenant_id == tenant_id)
            metric_rows = list((await db.execute(mstmt)).scalars().all())
            impressions = sum(int(r.impressions or 0) for r in metric_rows)
            clicks = sum(int(r.clicks or 0) for r in metric_rows)
            conversions = sum(int(r.conversions or 0) for r in metric_rows)
            spend = sum(float(r.spend or 0.0) for r in metric_rows)
            revenue = sum(float(r.revenue or 0.0) for r in metric_rows)
            return {
                "total_campaigns": len(campaigns),
                "active_campaigns": status_breakdown.get("active", 0),
                "total_budget": round(total_budget, 2),
                "total_spend": round(spend, 2),
                "total_impressions": impressions,
                "total_clicks": clicks,
                "total_conversions": conversions,
                "avg_ctr": round((clicks / impressions) * 100, 2) if impressions else 0.0,
                "blended_roi": round(((revenue - spend) / spend) * 100, 1) if spend else 0.0,
                "status_breakdown": status_breakdown,
            }
        except Exception as exc:
            logger.warning("get_marketing_metrics degraded (missing tables or DB error): %s", exc)
            return dict(_EMPTY_MARKETING_METRICS)
