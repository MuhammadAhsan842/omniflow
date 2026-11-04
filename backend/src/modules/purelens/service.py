"""PureLens business logic."""

from __future__ import annotations

from typing import Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.db.base import Base
from src.modules.purelens.models import Complaint, Sample, Supplier, Verdict

_PURELENS_TABLES = [
    Supplier.__table__,
    Sample.__table__,
    Complaint.__table__,
    Verdict.__table__,
]


async def ensure_purelens_tables(engine) -> None:
    async with engine.begin() as conn:
        await conn.run_sync(lambda sc: Base.metadata.create_all(sc, tables=_PURELENS_TABLES))


class PureLensService:
    @staticmethod
    async def list_suppliers(tenant_id: str, db: AsyncSession) -> list[Supplier]:
        stmt = select(Supplier).where(Supplier.tenant_id == tenant_id).order_by(Supplier.name)
        return list((await db.execute(stmt)).scalars().all())

    @staticmethod
    async def list_samples(tenant_id: str, db: AsyncSession) -> list[Sample]:
        stmt = select(Sample).where(Sample.tenant_id == tenant_id).order_by(Sample.sample_code)
        return list((await db.execute(stmt)).scalars().all())

    @staticmethod
    async def get_sample(tenant_id: str, sample_id: str, db: AsyncSession) -> Optional[Sample]:
        stmt = select(Sample).where(Sample.tenant_id == tenant_id, Sample.id == sample_id)
        return (await db.execute(stmt)).scalar_one_or_none()

    @staticmethod
    async def get_supplier(tenant_id: str, supplier_id: str, db: AsyncSession) -> Optional[Supplier]:
        stmt = select(Supplier).where(Supplier.tenant_id == tenant_id, Supplier.id == supplier_id)
        return (await db.execute(stmt)).scalar_one_or_none()

    @staticmethod
    async def list_complaints(
        tenant_id: str, db: AsyncSession, *, supplier_id: Optional[str] = None
    ) -> list[Complaint]:
        stmt = select(Complaint).where(Complaint.tenant_id == tenant_id)
        if supplier_id:
            stmt = stmt.where(Complaint.supplier_id == supplier_id)
        return list((await db.execute(stmt)).scalars().all())

    @staticmethod
    async def list_verdicts(tenant_id: str, db: AsyncSession, *, sample_id: Optional[str] = None) -> list[Verdict]:
        stmt = select(Verdict).where(Verdict.tenant_id == tenant_id)
        if sample_id:
            stmt = stmt.where(Verdict.sample_id == sample_id)
        stmt = stmt.order_by(Verdict.created_at.desc())
        return list((await db.execute(stmt)).scalars().all())

    @staticmethod
    async def save_verdict(
        *,
        tenant_id: str,
        sample_id: str,
        tier: str,
        thread_id: Optional[str],
        interrupt_id: Optional[str],
        dossier_summary: Optional[str],
        db: AsyncSession,
    ) -> Verdict:
        v = Verdict(
            tenant_id=tenant_id,
            sample_id=sample_id,
            tier=tier,
            thread_id=thread_id,
            interrupt_id=interrupt_id,
            dossier_summary=dossier_summary,
        )
        db.add(v)
        await db.flush()
        return v

    @staticmethod
    def build_inspection_goal(sample: Sample, supplier: Optional[Supplier], complaints: list[Complaint]) -> str:
        supplier_name = supplier.name if supplier else "Unknown supplier"
        region = sample.region or (supplier.region if supplier else "unknown")
        prior = supplier.prior_violations if supplier else 0
        licence = supplier.licence_status if supplier else "unknown"
        docs = supplier.doc_completeness if supplier else 0.0
        complaint_lines = "; ".join(c.summary[:120] for c in complaints[:5]) or "none seeded nearby"
        seed = sample.seed_signals or "geo=0,supplier=0,complaint=0"
        tier = sample.preliminary_tier or "MEDIUM"
        return (
            f"PureLens milk adulteration inspection. "
            f"Sample {sample.sample_code} from supplier \"{supplier_name}\" in {region}. "
            f"Collection date {sample.collected_at or 'unknown'}. GPS {sample.gps or 'unknown'}. "
            f"Field notes: {sample.notes or 'none'}. "
            f"Supplier record: prior_violations={prior}, licence_status={licence}, "
            f"doc_completeness={docs:.2f}. "
            f"Nearby seeded complaints: {complaint_lines}. "
            f"PRELIMINARY_SIGNAL_LEVEL={tier}. "
            f"PURELENS_SEED_SIGNALS:{seed}. "
            f"Run the full PureLens sequence: insight framing, then visual/geo/supplier/complaint "
            f"in parallel, then report, then verify. "
            f"If PRELIMINARY_SIGNAL_LEVEL is HIGH or CRITICAL, include staging→interrupt→commit "
            f"after verify so a human inspector must approve filing. "
            f"If LOW or MEDIUM, do not add interrupt. "
            f"Never claim lab confirmation or invent accuracy percentages."
        )
