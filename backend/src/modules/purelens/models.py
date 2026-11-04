"""PureLens milk-inspection models (Supplier, Sample/Case, Complaint, Verdict)."""

from __future__ import annotations

import uuid as uuid_module

from sqlalchemy import Column, Float, ForeignKey, Integer, String, Text

from src.db.base import Base, TenantMixin, TimestampMixin


class Supplier(Base, TimestampMixin, TenantMixin):
    __tablename__ = "purelens_suppliers"

    id = Column(String, primary_key=True, default=lambda: str(uuid_module.uuid4()))
    name = Column(String, nullable=False, index=True)
    region = Column(String, nullable=True)
    licence_status = Column(String, default="valid")  # valid | incomplete | lapsed
    prior_violations = Column(Integer, default=0)
    doc_completeness = Column(Float, default=1.0)  # 0..1
    notes = Column(Text, nullable=True)


class Sample(Base, TimestampMixin, TenantMixin):
    """A milk inspection case."""

    __tablename__ = "purelens_samples"

    id = Column(String, primary_key=True, default=lambda: str(uuid_module.uuid4()))
    sample_code = Column(String, nullable=False, index=True)
    supplier_id = Column(String, ForeignKey("purelens_suppliers.id"), nullable=True)
    region = Column(String, nullable=True)
    gps = Column(String, nullable=True)
    collected_at = Column(String, nullable=True)
    notes = Column(Text, nullable=True)
    status = Column(String, default="queued")  # queued | open | review | closed
    # Demo control: expected/seeded preliminary tier for planner + seed signals
    preliminary_tier = Column(String, default="MEDIUM")  # LOW|MEDIUM|HIGH|CRITICAL
    seed_signals = Column(String, nullable=True)  # e.g. geo=2,supplier=2,complaint=2
    demo_key = Column(String, nullable=True, index=True)  # clean | gate | None
    photo_data_url = Column(Text, nullable=True)


class Complaint(Base, TimestampMixin, TenantMixin):
    __tablename__ = "purelens_complaints"

    id = Column(String, primary_key=True, default=lambda: str(uuid_module.uuid4()))
    supplier_id = Column(String, ForeignKey("purelens_suppliers.id"), nullable=True)
    region = Column(String, nullable=True)
    channel = Column(String, default="whatsapp")
    summary = Column(Text, nullable=False)
    reported_at = Column(String, nullable=True)


class Verdict(Base, TimestampMixin, TenantMixin):
    __tablename__ = "purelens_verdicts"

    id = Column(String, primary_key=True, default=lambda: str(uuid_module.uuid4()))
    sample_id = Column(String, ForeignKey("purelens_samples.id"), nullable=False, index=True)
    tier = Column(String, nullable=False)  # LOW|MEDIUM|HIGH|CRITICAL
    thread_id = Column(String, nullable=True)
    interrupt_id = Column(String, nullable=True)
    dossier_summary = Column(Text, nullable=True)
    source = Column(String, default="inspection_run")
