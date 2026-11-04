#!/usr/bin/env python3
"""Seed PureLens Mauritius regulator demo data.

Idempotent — skips if any purelens_samples already exist for the tenant.
Hard-wires:
  - demo_key=clean  → LOW (no HITL)
  - demo_key=gate   → CRITICAL (HITL interrupt expected)

Run from backend/:

    PYTHONPATH=. python scripts/seed_purelens_demo.py
"""
from __future__ import annotations

import asyncio
import sys
import uuid
from pathlib import Path

_BACKEND_ROOT = Path(__file__).resolve().parent.parent
if str(_BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(_BACKEND_ROOT))

from sqlalchemy import select  # noqa: E402

from src.auth.models import User  # noqa: E402
from src.db.session import async_session, engine  # noqa: E402
from src.modules.purelens.models import Complaint, Sample, Supplier  # noqa: E402
from src.modules.purelens.service import ensure_purelens_tables  # noqa: E402


def _uid() -> str:
    return str(uuid.uuid4())


async def _resolve_user() -> tuple[str | None, str | None]:
    async with async_session() as db:
        result = await db.execute(select(User).limit(1))
        user = result.scalar_one_or_none()
        return (user.tenant_id, str(user.id)) if user else (None, None)


async def main() -> int:
    await ensure_purelens_tables(engine)
    tenant_id, user_id = await _resolve_user()
    if not tenant_id:
        print("No user found — run db seed / setup_user first.")
        return 1
    print(f"Seeding PureLens demo for tenant={tenant_id}")

    async with async_session() as db:
        existing = (
            await db.execute(select(Sample).where(Sample.tenant_id == tenant_id).limit(1))
        ).scalar_one_or_none()
        if existing:
            print("PureLens samples already present — skipping (idempotent).")
            return 0

        suppliers_spec = [
            ("Port Louis Dairy Co-op", "Port Louis", "valid", 0, 0.95, "clean-history"),
            ("Flacq Fresh Farms", "Flacq", "incomplete", 3, 0.45, "repeat complaints"),
            ("Black River Valley Dairy", "Black River", "lapsed", 5, 0.25, "gate supplier"),
            ("Moka Highlands Creamery", "Moka", "valid", 0, 0.9, "clean"),
            ("Grand Baie Coastal Dairy", "Rivière du Rempart", "valid", 1, 0.7, "watchlist"),
        ]
        suppliers: dict[str, Supplier] = {}
        for name, region, licence, prior, docs, notes in suppliers_spec:
            s = Supplier(
                id=_uid(),
                tenant_id=tenant_id,
                name=name,
                region=region,
                licence_status=licence,
                prior_violations=prior,
                doc_completeness=docs,
                notes=notes,
            )
            db.add(s)
            suppliers[name] = s

        await db.flush()

        # Hard-wired demo cases first
        samples_spec = [
            (
                "MU-MLK-CLEAN",
                "Port Louis Dairy Co-op",
                "Port Louis",
                "-20.1609, 57.5012",
                "2026-08-05",
                "Routine morning intake. Mild foam only. Clean supplier history.",
                "LOW",
                "geo=0,supplier=0,complaint=0",
                "clean",
                "queued",
            ),
            (
                "MU-MLK-GATE",
                "Black River Valley Dairy",
                "Black River",
                "-20.3600, 57.3700",
                "2026-08-03",
                "Separation after rest. Risk corridor GPS. Incomplete docs. Complaint cluster.",
                "CRITICAL",
                "geo=2,supplier=2,complaint=2",
                "gate",
                "review",
            ),
            (
                "MU-MLK-2401",
                "Port Louis Dairy Co-op",
                "Port Louis",
                "-20.1609, 57.5012",
                "2026-08-05",
                "Routine check.",
                "LOW",
                "geo=0,supplier=0,complaint=0",
                None,
                "queued",
            ),
            (
                "MU-MLK-2407",
                "Flacq Fresh Farms",
                "Flacq",
                "-20.2000, 57.7100",
                "2026-08-04",
                "Greyish tint reported. Prior complaint cluster nearby.",
                "HIGH",
                "geo=1,supplier=1,complaint=1",
                None,
                "open",
            ),
            (
                "MU-MLK-2412",
                "Black River Valley Dairy",
                "Black River",
                "-20.3600, 57.3700",
                "2026-08-03",
                "Visible sediment. Docs incomplete.",
                "CRITICAL",
                "geo=2,supplier=1,complaint=1",
                None,
                "open",
            ),
            (
                "MU-MLK-2418",
                "Moka Highlands Creamery",
                "Moka",
                "-20.2180, 57.4960",
                "2026-08-02",
                "Clean appearance.",
                "LOW",
                "geo=0,supplier=0,complaint=0",
                None,
                "queued",
            ),
            (
                "MU-MLK-2422",
                "Grand Baie Coastal Dairy",
                "Rivière du Rempart",
                "-20.0060, 57.5800",
                "2026-08-01",
                "Watery taste complaints this week.",
                "MEDIUM",
                "geo=0,supplier=1,complaint=1",
                None,
                "open",
            ),
            (
                "MU-MLK-2425",
                "Flacq Fresh Farms",
                "Flacq",
                "-20.2100, 57.7200",
                "2026-07-30",
                "Foam abnormal; corridor fringe.",
                "HIGH",
                "geo=1,supplier=1,complaint=1",
                None,
                "open",
            ),
            (
                "MU-MLK-2430",
                "Moka Highlands Creamery",
                "Moka",
                "-20.2200, 57.5000",
                "2026-07-28",
                "No visual flags.",
                "LOW",
                "geo=0,supplier=0,complaint=0",
                None,
                "queued",
            ),
            (
                "MU-MLK-2433",
                "Grand Baie Coastal Dairy",
                "Rivière du Rempart",
                "-20.0100, 57.5850",
                "2026-07-27",
                "Container dented; one complaint.",
                "MEDIUM",
                "geo=0,supplier=0,complaint=1",
                None,
                "open",
            ),
            (
                "MU-MLK-2438",
                "Port Louis Dairy Co-op",
                "Port Louis",
                "-20.1650, 57.5050",
                "2026-07-25",
                "Spot check — clean.",
                "LOW",
                "geo=0,supplier=0,complaint=0",
                None,
                "queued",
            ),
            (
                "MU-MLK-2441",
                "Black River Valley Dairy",
                "Black River",
                "-20.3550, 57.3650",
                "2026-07-24",
                "Risk corridor + prior violations.",
                "HIGH",
                "geo=1,supplier=2,complaint=1",
                None,
                "open",
            ),
            (
                "MU-MLK-2444",
                "Flacq Fresh Farms",
                "Flacq",
                "-20.1950, 57.7050",
                "2026-07-22",
                "Incomplete licence paperwork.",
                "MEDIUM",
                "geo=0,supplier=2,complaint=0",
                None,
                "open",
            ),
            (
                "MU-MLK-2448",
                "Moka Highlands Creamery",
                "Moka",
                "-20.2150, 57.4900",
                "2026-07-20",
                "Clean highland intake.",
                "LOW",
                "geo=0,supplier=0,complaint=0",
                None,
                "queued",
            ),
            (
                "MU-MLK-2450",
                "Grand Baie Coastal Dairy",
                "Rivière du Rempart",
                "-20.0080, 57.5820",
                "2026-07-18",
                "Two SMS watery-taste reports.",
                "HIGH",
                "geo=0,supplier=1,complaint=2",
                None,
                "open",
            ),
        ]

        for code, sname, region, gps, collected, notes, tier, signals, demo_key, status in samples_spec:
            db.add(
                Sample(
                    id=_uid(),
                    tenant_id=tenant_id,
                    sample_code=code,
                    supplier_id=suppliers[sname].id,
                    region=region,
                    gps=gps,
                    collected_at=collected,
                    notes=notes,
                    status=status,
                    preliminary_tier=tier,
                    seed_signals=signals,
                    demo_key=demo_key,
                )
            )

        complaints_spec = [
            ("Black River Valley Dairy", "Black River", "whatsapp", "Milk tasted watery after boiling", "2026-07-28"),
            ("Black River Valley Dairy", "Black River", "sms", "White sediment at bottom of bottle", "2026-07-29"),
            ("Flacq Fresh Farms", "Flacq", "whatsapp", "Strange blue tint reported by neighbour", "2026-08-01"),
            ("Grand Baie Coastal Dairy", "Rivière du Rempart", "sms", "Watery taste this week", "2026-07-31"),
            ("Grand Baie Coastal Dairy", "Rivière du Rempart", "whatsapp", "Second watery taste report", "2026-08-01"),
        ]
        for sname, region, channel, summary, reported in complaints_spec:
            db.add(
                Complaint(
                    id=_uid(),
                    tenant_id=tenant_id,
                    supplier_id=suppliers[sname].id,
                    region=region,
                    channel=channel,
                    summary=summary,
                    reported_at=reported,
                )
            )

        await db.commit()
        print(f"Seeded {len(suppliers_spec)} suppliers, {len(samples_spec)} samples, {len(complaints_spec)} complaints.")
        print("Hard-wired: MU-MLK-CLEAN (LOW) and MU-MLK-GATE (CRITICAL).")
        return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
