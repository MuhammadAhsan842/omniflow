#!/usr/bin/env python3
"""Seed healthcare / payer-ops demo data — Meridian Health Plan.

Populates the three modules that otherwise render empty:
  - TalentFlow  → clinical hiring (jobs + candidates)
  - GrowthFlow  → provider-network contracting pipeline (opportunities)
  - MarketFlow  → member-outreach campaigns (+ performance metrics)

Idempotent — skips any module that already has rows for the resolved tenant.
Run from the backend/ directory:

    python scripts/seed_healthcare_demo.py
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
from src.modules.talent.models import Job, Candidate  # noqa: E402
from src.modules.sales.models import Opportunity  # noqa: E402
from src.modules.marketing.models import Campaign, CampaignMetrics  # noqa: E402
from src.modules.sales.service import ensure_sales_tables  # noqa: E402
from src.modules.marketing.service import ensure_marketing_tables  # noqa: E402

_now = datetime.utcnow()


def _uid() -> str:
    return str(uuid.uuid4())


# --------------------------------------------------------------------------
# TalentFlow — clinical roles a Medicare Advantage plan staffs
# --------------------------------------------------------------------------
JOBS = [
    ("Prior Authorization Nurse Reviewer (RN)", "Utilization Management", "Remote · CT", "open"),
    ("Clinical Appeals & Grievances Coordinator", "Appeals & Grievances", "Hartford, CT", "open"),
    ("Medical Director — Utilization Management", "Medical Affairs", "Remote", "open"),
    ("Complex Case Manager (RN)", "Care Management", "Remote · CT", "open"),
    ("Provider Network Contracting Specialist", "Network Management", "Hartford, CT", "open"),
    ("Medicare Member Services Representative", "Member Services", "New Haven, CT", "draft"),
]

# (first, last, job_index, status, screening_score, experience_years)
CANDIDATES = [
    ("Sarah", "Whitfield", 0, "interview", 0.91, 9),
    ("Marcus", "Ortega", 0, "screening", 0.78, 6),
    ("Dana", "Kowalski", 0, "new", 0.62, 4),
    ("Priya", "Raman", 1, "offer", 0.88, 11),
    ("James", "Calloway", 1, "screening", 0.71, 7),
    ("Elena", "Sokolova", 2, "interview", 0.94, 16),
    ("Robert", "Nguyen", 2, "screening", 0.83, 14),
    ("Aisha", "Bello", 3, "interview", 0.86, 8),
    ("Tom", "Lindqvist", 3, "new", 0.55, 3),
    ("Carla", "Mendez", 4, "offer", 0.89, 10),
    ("David", "Park", 4, "screening", 0.67, 5),
    ("Nadia", "Hassan", 5, "new", 0.74, 6),
]

# --------------------------------------------------------------------------
# GrowthFlow — provider-network contracting pipeline
# (amount = estimated annual in-network paid-claims value)
# --------------------------------------------------------------------------
# (name, practice, stage, amount, probability, source)
OPPORTUNITIES = [
    ("Hartford Cardiology — network contract", "Hartford Cardiology Associates", "negotiation", 1_200_000, 70, "referral"),
    ("Coastal Orthopedics — network contract", "Coastal Orthopedics Group", "proposal", 890_000, 55, "outbound"),
    ("New Haven Primary Care — network contract", "New Haven Primary Care Network", "qualified", 640_000, 40, "inbound"),
    ("Meridian Behavioral Health — network contract", "Meridian Behavioral Health Partners", "lead", 410_000, 20, "partner"),
    ("Statewide Oncology — network contract", "Statewide Oncology Specialists", "won", 1_850_000, 100, "referral"),
    ("Valley Imaging — network contract", "Valley Imaging & Radiology", "negotiation", 520_000, 65, "outbound"),
    ("Eastside Pediatrics — network contract", "Eastside Pediatrics", "qualified", 300_000, 35, "inbound"),
    ("Lakeshore Nephrology — network contract", "Lakeshore Nephrology", "lost", 480_000, 0, "outbound"),
]

# --------------------------------------------------------------------------
# MarketFlow — member-outreach campaigns
# metrics: impressions=members reached, clicks=engaged, conversions=action completed
# --------------------------------------------------------------------------
# (name, type, status, budget, channels, impressions, clicks, conversions, spend, revenue)
CAMPAIGNS = [
    ("AEP 2026 — Medicare Advantage Enrollment", "email", "active", 85_000, ["email", "direct_mail"],
     420_000, 38_400, 6_120, 61_000, 214_000),
    ("Diabetic Eye Exam — Care Gap Closure", "email", "active", 24_000, ["email", "sms"],
     88_000, 9_900, 2_240, 17_500, 71_000),
    ("Annual Wellness Visit Reminders", "content", "active", 32_000, ["email", "portal"],
     132_000, 14_200, 4_010, 22_800, 96_000),
    ("Flu & COVID Vaccination Drive", "event", "completed", 18_000, ["email", "community"],
     61_000, 7_300, 3_180, 16_400, 58_000),
    ("Medication Adherence Outreach", "email", "active", 21_000, ["sms", "phone"],
     54_000, 6_600, 1_980, 14_900, 47_000),
    ("New Member Onboarding Series", "email", "paused", 12_000, ["email"],
     19_000, 3_100, 880, 5_200, 12_000),
]


async def _resolve_user() -> tuple[str | None, str | None]:
    async with async_session() as db:
        res = await db.execute(select(User).where(User.email == "admin@omniflow.dev"))
        user = res.scalar_one_or_none()
        if user is None:
            user = (await db.execute(select(User).limit(1))).scalar_one_or_none()
        return (user.tenant_id, str(user.id)) if user else (None, None)


async def _seed_talent(db, tenant_id: str, user_id: str) -> str:
    if (await db.execute(select(Job).where(Job.tenant_id == tenant_id).limit(1))).scalar_one_or_none():
        return "• TalentFlow already has data — skipped."
    job_ids: list[str] = []
    for title, dept, loc, status in JOBS:
        jid = _uid()
        job_ids.append(jid)
        db.add(Job(
            id=jid, tenant_id=tenant_id, title=title, description=f"{title} — Meridian Health Plan.",
            department=dept, location=loc, status=status, posted_by=user_id, posted_at=_now,
            requirements=["Active RN / clinical license where applicable", "Medicare Advantage experience"],
            responsibilities=["Review cases against medical-necessity criteria", "Document determinations"],
        ))
    for first, last, jidx, status, score, years in CANDIDATES:
        db.add(Candidate(
            id=_uid(), tenant_id=tenant_id, first_name=first, last_name=last,
            email=f"{first.lower()}.{last.lower()}@example.com", status=status,
            job_id=job_ids[jidx], applied_at=_now - timedelta(days=years % 14 + 2),
            screening_score=score, skills=["utilization review", "clinical documentation"],
            experience_years=years,
        ))
    return f"• TalentFlow: {len(JOBS)} clinical roles + {len(CANDIDATES)} candidates."


async def _seed_sales(db, tenant_id: str, user_id: str) -> str:
    if (await db.execute(
        select(Opportunity).where(Opportunity.tenant_id == tenant_id).limit(1)
    )).scalar_one_or_none():
        return "• GrowthFlow already has data — skipped."
    for name, practice, stage, amount, prob, source in OPPORTUNITIES:
        db.add(Opportunity(
            id=_uid(), tenant_id=tenant_id, name=name, company_name=practice,
            contact_email=f"contracts@{practice.split()[0].lower()}.example",
            stage=stage, amount=float(amount), currency="USD", probability=float(prob),
            expected_close_date=_now + timedelta(days=45), assigned_to=user_id, source=source,
            description="Provider-network contracting opportunity.",
        ))
    return f"• GrowthFlow: {len(OPPORTUNITIES)} provider-contracting opportunities."


async def _seed_marketing(db, tenant_id: str, user_id: str) -> str:
    if (await db.execute(
        select(Campaign).where(Campaign.tenant_id == tenant_id).limit(1)
    )).scalar_one_or_none():
        return "• MarketFlow already has data — skipped."
    for name, ctype, status, budget, channels, impr, clicks, conv, spend, rev in CAMPAIGNS:
        cid = _uid()
        db.add(Campaign(
            id=cid, tenant_id=tenant_id, name=name, campaign_type=ctype, status=status,
            start_date=_now - timedelta(days=24), end_date=_now + timedelta(days=14),
            budget=float(budget), currency="USD", created_by=user_id,
            channels=channels, target_audience={"segment": "Medicare Advantage members"},
            description="Member-outreach campaign.",
        ))
        db.add(CampaignMetrics(
            id=_uid(), tenant_id=tenant_id, campaign_id=cid, date=_now,
            impressions=impr, clicks=clicks, conversions=conv,
            ctr=round(clicks / impr * 100, 2), cpc=round(spend / max(clicks, 1), 2),
            roi=round((rev - spend) / max(spend, 1) * 100, 1), spend=float(spend), revenue=float(rev),
        ))
    return f"• MarketFlow: {len(CAMPAIGNS)} member-outreach campaigns with metrics."


async def main() -> int:
    await ensure_sales_tables(engine)
    await ensure_marketing_tables(engine)

    tenant_id, user_id = await _resolve_user()
    if not tenant_id:
        print("No users found — register a user first, then re-run.", file=sys.stderr)
        return 1
    print(f"Seeding Meridian Health Plan demo data for tenant={tenant_id}")

    async with async_session() as db:
        print(await _seed_talent(db, tenant_id, user_id))
        await db.commit()
        print(await _seed_sales(db, tenant_id, user_id))
        await db.commit()
        print(await _seed_marketing(db, tenant_id, user_id))
        await db.commit()
    print("Done.")
    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
