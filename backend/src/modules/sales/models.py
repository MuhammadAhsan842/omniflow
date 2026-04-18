"""Sales module models."""

from datetime import datetime
from sqlalchemy import Column, String, Float, DateTime, ForeignKey, JSON
import enum
import uuid as uuid_module

from src.db.base import Base, TimestampMixin, TenantMixin


class OpportunityStage(str, enum.Enum):
    """Sales opportunity stage."""
    LEAD = "lead"
    QUALIFIED = "qualified"
    PROPOSAL = "proposal"
    NEGOTIATION = "negotiation"
    WON = "won"
    LOST = "lost"


class OpportunitySeverity(str, enum.Enum):
    """Opportunity severity."""
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class Opportunity(Base, TimestampMixin, TenantMixin):
    """Sales opportunity."""

    __tablename__ = "opportunities"

    id = Column(String, primary_key=True, default=lambda: str(uuid_module.uuid4()))
    name = Column(String, index=True)
    description = Column(String, nullable=True)
    company_name = Column(String)
    contact_email = Column(String)
    contact_phone = Column(String, nullable=True)
    stage = Column(String, default="lead")
    severity = Column(String, default="medium")
    amount = Column(Float)
    currency = Column(String, default="USD")
    probability = Column(Float)  # 0-100
    expected_close_date = Column(DateTime)
    assigned_to = Column(String, ForeignKey("users.id"))
    source = Column(String)  # referral, inbound, outbound, partner, other
    notes = Column(String, nullable=True)
    extra_metadata = Column("metadata", JSON, nullable=True)


class Deal(Base, TimestampMixin, TenantMixin):
    """Closed deal record."""

    __tablename__ = "deals"

    id = Column(String, primary_key=True, default=lambda: str(uuid_module.uuid4()))
    opportunity_id = Column(String, ForeignKey("opportunities.id"))
    deal_name = Column(String)
    company_name = Column(String)
    amount = Column(Float)
    currency = Column(String, default="USD")
    closed_date = Column(DateTime)
    closed_by = Column(String, ForeignKey("users.id"))
    contract_url = Column(String, nullable=True)
    notes = Column(String, nullable=True)


class SalesPipeline(Base, TimestampMixin, TenantMixin):
    """Sales pipeline view."""

    __tablename__ = "sales_pipelines"

    id = Column(String, primary_key=True, default=lambda: str(uuid_module.uuid4()))
    name = Column(String)
    owner_id = Column(String, ForeignKey("users.id"))
    description = Column(String, nullable=True)
    stages = Column(JSON)  # Order of stages in pipeline
    active = Column(String, default="true")
