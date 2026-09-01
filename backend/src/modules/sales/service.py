"""Sales module business logic — powers the GrowthFlow surface."""

import logging
import uuid as uuid_module
from datetime import datetime
from typing import Optional

from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from src.db.base import Base
from src.modules.sales.models import Opportunity, Deal, SalesPipeline
from src.events.producer import publish_event, EventType

logger = logging.getLogger(__name__)

# Tables this module owns — created on startup via ensure_sales_tables().
_SALES_TABLES = [Opportunity.__table__, Deal.__table__, SalesPipeline.__table__]

_OPEN_STAGES = ("lead", "qualified", "proposal", "negotiation")
_CLOSED_STAGES = ("won", "lost")

_EMPTY_PIPELINE_METRICS = {
    "open_opportunities": 0,
    "total_pipeline_value": 0.0,
    "weighted_pipeline_value": 0.0,
    "won_value": 0.0,
    "won_count": 0,
    "lost_count": 0,
    "win_rate": 0.0,
    "avg_deal_size": 0.0,
    "stage_breakdown": {s: 0 for s in (*_OPEN_STAGES, *_CLOSED_STAGES)},
}


async def ensure_sales_tables(engine) -> None:
    """Create the sales tables if they do not exist (idempotent)."""
    async with engine.begin() as conn:
        await conn.run_sync(lambda sc: Base.metadata.create_all(sc, tables=_SALES_TABLES))


async def _safe_publish(**kwargs) -> None:
    try:
        await publish_event(**kwargs)
    except Exception as exc:  # event bus is best-effort, never block a write
        logger.debug("sales event publish skipped: %s", exc)


class SalesService:
    """Sales pipeline business logic."""

    @staticmethod
    async def list_opportunities(tenant_id: str, db: AsyncSession) -> list[Opportunity]:
        stmt = (
            select(Opportunity)
            .where(Opportunity.tenant_id == tenant_id)
            .order_by(Opportunity.created_at.desc())
        )
        result = await db.execute(stmt)
        return list(result.scalars().all())

    @staticmethod
    async def create_opportunity(
        tenant_id: str,
        name: str,
        company_name: str,
        contact_email: str,
        amount: float,
        stage: str,
        probability: float,
        source: str,
        created_by: str,
        db: AsyncSession,
        expected_close_date: Optional[datetime] = None,
        description: Optional[str] = None,
    ) -> Opportunity:
        opp = Opportunity(
            id=str(uuid_module.uuid4()),
            tenant_id=tenant_id,
            name=name,
            description=description,
            company_name=company_name,
            contact_email=contact_email,
            stage=stage if stage in (*_OPEN_STAGES, *_CLOSED_STAGES) else "lead",
            amount=float(amount),
            currency="USD",
            probability=max(0.0, min(100.0, float(probability))),
            expected_close_date=expected_close_date or datetime.utcnow(),
            assigned_to=created_by,
            source=source or "inbound",
        )
        db.add(opp)
        await db.flush()
        await _safe_publish(
            event_type=EventType.AGENT_DECISION,
            tenant_id=tenant_id,
            user_id=created_by,
            data={"action": "opportunity_created", "opportunity_id": opp.id, "amount": amount},
        )
        return opp

    @staticmethod
    async def update_stage(
        opportunity_id: str, stage: str, actor_id: str, db: AsyncSession
    ) -> tuple[Opportunity, Optional[Deal]]:
        """Move an opportunity to a new stage. Reaching `won` mints a Deal."""
        opp = await db.get(Opportunity, opportunity_id)
        if opp is None:
            raise ValueError(f"Opportunity {opportunity_id} not found")
        opp.stage = stage
        deal: Optional[Deal] = None
        if stage == "won":
            opp.probability = 100.0
            deal = Deal(
                id=str(uuid_module.uuid4()),
                tenant_id=opp.tenant_id,
                opportunity_id=opp.id,
                deal_name=opp.name,
                company_name=opp.company_name,
                amount=opp.amount,
                currency=opp.currency,
                closed_date=datetime.utcnow(),
                closed_by=actor_id,
            )
            db.add(deal)
        elif stage == "lost":
            opp.probability = 0.0
        await db.flush()
        await _safe_publish(
            event_type=EventType.AGENT_DECISION,
            tenant_id=opp.tenant_id,
            user_id=actor_id,
            data={"action": "opportunity_stage_changed", "opportunity_id": opp.id, "stage": stage},
        )
        return opp, deal

    @staticmethod
    async def list_deals(tenant_id: str, db: AsyncSession) -> list[Deal]:
        stmt = (
            select(Deal).where(Deal.tenant_id == tenant_id).order_by(Deal.closed_date.desc())
        )
        result = await db.execute(stmt)
        return list(result.scalars().all())

    @staticmethod
    async def get_pipeline_metrics(tenant_id: str, db: AsyncSession) -> dict:
        """Aggregate pipeline health — the numbers GrowthFlow shows up top."""
        try:
            opps = await SalesService.list_opportunities(tenant_id, db)
            stage_breakdown = {s: 0 for s in (*_OPEN_STAGES, *_CLOSED_STAGES)}
            total_value = 0.0
            weighted = 0.0
            won_value = 0.0
            won_count = 0
            lost_count = 0
            for o in opps:
                stage = (o.stage or "lead").lower()
                stage_breakdown[stage] = stage_breakdown.get(stage, 0) + 1
                amount = float(o.amount or 0.0)
                if stage in _OPEN_STAGES:
                    total_value += amount
                    weighted += amount * (float(o.probability or 0.0) / 100.0)
                elif stage == "won":
                    won_value += amount
                    won_count += 1
                elif stage == "lost":
                    lost_count += 1
            decided = won_count + lost_count
            return {
                "open_opportunities": sum(stage_breakdown[s] for s in _OPEN_STAGES),
                "total_pipeline_value": round(total_value, 2),
                "weighted_pipeline_value": round(weighted, 2),
                "won_value": round(won_value, 2),
                "won_count": won_count,
                "lost_count": lost_count,
                "win_rate": round((won_count / decided) * 100, 1) if decided else 0.0,
                "avg_deal_size": round(won_value / won_count, 2) if won_count else 0.0,
                "stage_breakdown": stage_breakdown,
            }
        except Exception as exc:
            logger.warning("get_pipeline_metrics degraded (missing tables or DB error): %s", exc)
            return dict(_EMPTY_PIPELINE_METRICS)

    @staticmethod
    async def list_pipelines(tenant_id: str, db: AsyncSession) -> list[SalesPipeline]:
        stmt = select(SalesPipeline).where(SalesPipeline.tenant_id == tenant_id)
        result = await db.execute(stmt)
        return list(result.scalars().all())

    @staticmethod
    async def sync_to_twenty(tenant_id: str, db: AsyncSession) -> dict:
        """Push each opportunity's provider practice into Twenty CRM as a company.

        Idempotent — companies already present in Twenty (matched by name) are
        skipped. Real two-way integration: read the live company list, write the
        missing ones via Twenty Core REST.
        """
        from src.integrations.twenty_client import TwentyRestClient

        client = TwentyRestClient()
        if not client.configured():
            return {"ok": False, "error": "Twenty CRM is not configured",
                    "created": [], "skipped": [], "errors": []}

        opps = await SalesService.list_opportunities(tenant_id, db)
        practices = sorted({
            (o.company_name or "").strip() for o in opps if (o.company_name or "").strip()
        })

        # Existing Twenty companies (defensive parse — Twenty REST may nest under `data`).
        # `?limit=200` overrides Twenty's default 60-row page so idempotency holds.
        existing: set[str] = set()
        listing = await client.request("GET", f"{client.rest_prefix}/companies?limit=200")
        if listing.get("ok"):
            payload = listing.get("data") or {}
            rows: list = []
            if isinstance(payload, dict):
                inner = payload.get("data")
                if isinstance(inner, dict):
                    rows = inner.get("companies") or []
                rows = rows or payload.get("companies") or []
            elif isinstance(payload, list):
                rows = payload
            for r in rows:
                nm = (r.get("name") if isinstance(r, dict) else "") or ""
                if nm.strip():
                    existing.add(nm.strip().lower())

        created: list[str] = []
        skipped: list[str] = []
        errors: list[dict] = []
        for name in practices:
            if name.lower() in existing:
                skipped.append(name)
                continue
            res = await client.create_company(name)
            if res.get("ok"):
                created.append(name)
            else:
                errors.append({
                    "name": name,
                    "detail": str(res.get("data") or res.get("error"))[:200],
                })

        return {
            "ok": True,
            "created": created,
            "skipped": skipped,
            "errors": errors,
            "twenty_total": len(existing) + len(created),
            "provider": "twenty",
        }
