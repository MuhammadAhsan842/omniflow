"""Tests for the new GrowthFlow (sales) and MarketFlow (marketing) modules.

These modules previously had ORM models only — no routes, no service, no API.
The tests exercise the service layer against an in-memory SQLite DB and assert
the metric aggregation that the frontend pages depend on.
"""

import uuid

from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from src.db.base import Base
import src.auth.models  # noqa: F401 — registers the `users` table so module FKs resolve
from src.modules.sales.service import SalesService, _SALES_TABLES
from src.modules.marketing.service import MarketingService, _MARKETING_TABLES
from src.modules.marketing.models import CampaignMetrics

TENANT = "tenant-test"
ACTOR = "user-test"


async def _session(tables) -> AsyncSession:
    engine = create_async_engine(
        "sqlite+aiosqlite:///:memory:",
        poolclass=StaticPool,
        connect_args={"check_same_thread": False},
    )
    async with engine.begin() as conn:
        await conn.run_sync(lambda sc: Base.metadata.create_all(sc, tables=tables))
    factory = sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    return factory()


# --------------------------------------------------------------------------
# Sales / GrowthFlow
# --------------------------------------------------------------------------

async def test_sales_create_and_list_opportunity():
    db = await _session(_SALES_TABLES)
    try:
        opp = await SalesService.create_opportunity(
            tenant_id=TENANT, name="Acme Expansion", company_name="Acme",
            contact_email="cfo@acme.com", amount=10000.0, stage="qualified",
            probability=40.0, source="inbound", created_by=ACTOR, db=db,
        )
        await db.commit()
        assert opp.id
        rows = await SalesService.list_opportunities(TENANT, db)
        assert len(rows) == 1
        assert rows[0].company_name == "Acme"
    finally:
        await db.close()


async def test_sales_pipeline_metrics_weighting():
    db = await _session(_SALES_TABLES)
    try:
        await SalesService.create_opportunity(
            tenant_id=TENANT, name="Deal A", company_name="A", contact_email="a@a.com",
            amount=10000.0, stage="qualified", probability=40.0, source="inbound",
            created_by=ACTOR, db=db,
        )
        await SalesService.create_opportunity(
            tenant_id=TENANT, name="Deal B", company_name="B", contact_email="b@b.com",
            amount=20000.0, stage="proposal", probability=60.0, source="outbound",
            created_by=ACTOR, db=db,
        )
        await db.commit()
        m = await SalesService.get_pipeline_metrics(TENANT, db)
        assert m["open_opportunities"] == 2
        assert m["total_pipeline_value"] == 30000.0
        # weighted = 10000*0.4 + 20000*0.6 = 4000 + 12000
        assert m["weighted_pipeline_value"] == 16000.0
        assert m["stage_breakdown"]["qualified"] == 1
    finally:
        await db.close()


async def test_sales_won_stage_mints_a_deal():
    db = await _session(_SALES_TABLES)
    try:
        opp = await SalesService.create_opportunity(
            tenant_id=TENANT, name="Big Deal", company_name="BigCo", contact_email="x@b.com",
            amount=50000.0, stage="negotiation", probability=80.0, source="partner",
            created_by=ACTOR, db=db,
        )
        await db.commit()
        updated, deal = await SalesService.update_stage(opp.id, "won", ACTOR, db)
        await db.commit()
        assert updated.stage == "won"
        assert deal is not None and deal.amount == 50000.0
        deals = await SalesService.list_deals(TENANT, db)
        assert len(deals) == 1
        m = await SalesService.get_pipeline_metrics(TENANT, db)
        assert m["won_count"] == 1
        assert m["won_value"] == 50000.0
        assert m["win_rate"] == 100.0
    finally:
        await db.close()


# --------------------------------------------------------------------------
# Marketing / MarketFlow
# --------------------------------------------------------------------------

async def test_marketing_create_and_status():
    db = await _session(_MARKETING_TABLES)
    try:
        c = await MarketingService.create_campaign(
            tenant_id=TENANT, name="Spring Launch", campaign_type="email",
            budget=5000.0, channels=["email"], created_by=ACTOR, db=db,
        )
        await db.commit()
        assert c.status == "draft"
        updated = await MarketingService.update_status(c.id, "active", ACTOR, db)
        await db.commit()
        assert updated.status == "active"
        campaigns = await MarketingService.list_campaigns(TENANT, db)
        assert len(campaigns) == 1
    finally:
        await db.close()


async def test_marketing_metrics_aggregation():
    db = await _session(_MARKETING_TABLES)
    try:
        c = await MarketingService.create_campaign(
            tenant_id=TENANT, name="PPC Drive", campaign_type="ppc",
            budget=8000.0, channels=["google"], created_by=ACTOR, db=db,
        )
        await db.commit()
        db.add(CampaignMetrics(
            id=str(uuid.uuid4()), tenant_id=TENANT, campaign_id=c.id,
            impressions=10000, clicks=500, conversions=50,
            ctr=5.0, cpc=2.0, roi=0.0, spend=1000.0, revenue=4000.0,
        ))
        await db.commit()
        m = await MarketingService.get_marketing_metrics(TENANT, db)
        assert m["total_campaigns"] == 1
        assert m["total_impressions"] == 10000
        assert m["total_clicks"] == 500
        assert m["avg_ctr"] == 5.0  # 500/10000
        assert m["blended_roi"] == 300.0  # (4000-1000)/1000

        perf = await MarketingService.list_campaign_performance(TENANT, db)
        assert perf[0]["performance"]["conversions"] == 50
        assert perf[0]["performance"]["roi"] == 300.0
    finally:
        await db.close()


async def test_metrics_degrade_gracefully_on_missing_tables():
    # No tables created — service must return zeroed metrics, not raise.
    db = await _session([])
    try:
        sm = await SalesService.get_pipeline_metrics(TENANT, db)
        assert sm["open_opportunities"] == 0
        mm = await MarketingService.get_marketing_metrics(TENANT, db)
        assert mm["total_campaigns"] == 0
    finally:
        await db.close()
