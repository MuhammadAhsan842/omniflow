#!/usr/bin/env python3
"""Seed demo data for GrowthFlow (sales) and MarketFlow (marketing).

Idempotent — skips a module if it already has rows for the resolved tenant.
Run from the backend/ directory:

    python scripts/seed_growthflow_marketflow.py

Uses DATABASE_URL from the environment (same as the app).
"""
from __future__ import annotations

import asyncio
import sys
import uuid
from datetime import datetime, timedelta
from pathlib import Path

_BACKEND_ROOT = Path(__file__).resolve().parent.parent
if str(_BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(_BACKEND_ROOT))

from sqlalchemy import select  # noqa: E402

from src.db.session import async_session, engine  # noqa: E402
from src.auth.models import User  # noqa: E402
from src.modules.sales.models import Opportunity  # noqa: E402
from src.modules.marketing.models import Campaign, CampaignMetrics  # noqa: E402
from src.modules.sales.service import ensure_sales_tables  # noqa: E402
from src.modules.marketing.service import ensure_marketing_tables  # noqa: E402

OPPORTUNITIES = [
    ("Stripe — Platform expansion", "Stripe", "negotiation", 80000, 75, "partner"),
    ("Figma — Enterprise rollout", "Figma", "proposal", 70000, 55, "inbound"),
    ("Notion — Team upgrade", "Notion", "qualified", 32000, 40, "inbound"),
    ("Airbnb — Workflow pilot", "Airbnb", "lead", 54000, 20, "outbound"),
    ("Anthropic — Annual contract", "Anthropic", "won", 120000, 100, "referral"),
    ("Intact Solutions — Renewal", "Intact Solutions", "lost", 18000, 0, "outbound"),
]

CAMPAIGNS = [
    ("Q3 Product Launch", "email", "active", 24000, ["email"], 142000, 6800, 320, 5200, 19400),
    ("Enterprise Webinar Series", "webinar", "active", 16000, ["email", "social"], 88000, 3100, 210, 3400, 11800),
    ("Always-On Search", "ppc", "active", 30000, ["google"], 410000, 12600, 540, 11200, 28900),
    ("Brand Refresh", "content", "completed", 12000, ["blog", "social"], 96000, 2400, 95, 4100, 6200),
    ("Spring Nurture", "email", "paused", 9000, ["email"], 54000, 1900, 70, 2200, 4100),
]


async def _resolve_tenant() -> str | None:
    async with async_session() as db:
        res = await db.execute(select(User).limit(1))
        user = res.scalar_one_or_none()
        return (user.tenant_id, str(user.id)) if user else (None, None)


async def main() -> int:
    await ensure_sales_tables(engine)
    await ensure_marketing_tables(engine)

    tenant_id, user_id = await _resolve_tenant()
    if not tenant_id:
        print("No users found — register a user first, then re-run.", file=sys.stderr)
        return 1
    print(f"Seeding for tenant={tenant_id}")

    async with async_session() as db:
        existing = await db.execute(
            select(Opportunity).where(Opportunity.tenant_id == tenant_id).limit(1)
        )
        if existing.scalar_one_or_none():
            print("• Sales already has data — skipping opportunities.")
        else:
            for name, company, stage, amount, prob, source in OPPORTUNITIES:
                db.add(Opportunity(
                    id=str(uuid.uuid4()), tenant_id=tenant_id, name=name,
                    company_name=company, contact_email=f"deals@{company.split()[0].lower()}.com",
                    stage=stage, amount=float(amount), currency="USD", probability=float(prob),
                    expected_close_date=datetime.utcnow() + timedelta(days=30),
                    assigned_to=user_id, source=source,
                ))
            print(f"• Inserted {len(OPPORTUNITIES)} opportunities.")

        existing_c = await db.execute(
            select(Campaign).where(Campaign.tenant_id == tenant_id).limit(1)
        )
        if existing_c.scalar_one_or_none():
            print("• Marketing already has data — skipping campaigns.")
        else:
            for name, ctype, status, budget, channels, impr, clicks, conv, spend, rev in CAMPAIGNS:
                cid = str(uuid.uuid4())
                db.add(Campaign(
                    id=cid, tenant_id=tenant_id, name=name, campaign_type=ctype,
                    status=status, start_date=datetime.utcnow() - timedelta(days=20),
                    end_date=datetime.utcnow() + timedelta(days=10), budget=float(budget),
                    currency="USD", created_by=user_id, channels=channels, target_audience={},
                ))
                db.add(CampaignMetrics(
                    id=str(uuid.uuid4()), tenant_id=tenant_id, campaign_id=cid,
                    date=datetime.utcnow(), impressions=impr, clicks=clicks, conversions=conv,
                    ctr=round(clicks / impr * 100, 2), cpc=round(spend / max(clicks, 1), 2),
                    roi=round((rev - spend) / max(spend, 1) * 100, 1), spend=float(spend),
                    revenue=float(rev),
                ))
            print(f"• Inserted {len(CAMPAIGNS)} campaigns with metrics.")

        await db.commit()
    print("Done.")
    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
