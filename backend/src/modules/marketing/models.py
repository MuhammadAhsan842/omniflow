"""Marketing module models."""

from datetime import datetime
from sqlalchemy import Column, String, Float, DateTime, ForeignKey, JSON, Integer
import enum
import uuid as uuid_module

from src.db.base import Base, TimestampMixin, TenantMixin


class CampaignStatus(str, enum.Enum):
    """Campaign status."""
    DRAFT = "draft"
    SCHEDULED = "scheduled"
    ACTIVE = "active"
    PAUSED = "paused"
    COMPLETED = "completed"
    CANCELLED = "cancelled"


class CampaignType(str, enum.Enum):
    """Campaign type."""
    EMAIL = "email"
    SOCIAL = "social"
    PPC = "ppc"
    CONTENT = "content"
    EVENT = "event"
    WEBINAR = "webinar"


class Campaign(Base, TimestampMixin, TenantMixin):
    """Marketing campaign."""

    __tablename__ = "campaigns"

    id = Column(String, primary_key=True, default=lambda: str(uuid_module.uuid4()))
    name = Column(String, index=True)
    description = Column(String, nullable=True)
    campaign_type = Column(String)
    status = Column(String, default="draft")
    start_date = Column(DateTime)
    end_date = Column(DateTime)
    budget = Column(Float)
    currency = Column(String, default="USD")
    created_by = Column(String, ForeignKey("users.id"))
    channels = Column(JSON)  # List of channels (email, social, ppc, etc.)
    target_audience = Column(JSON)
    extra_metadata = Column("metadata", JSON, nullable=True)


class CampaignMetrics(Base, TimestampMixin, TenantMixin):
    """Campaign performance metrics."""

    __tablename__ = "campaign_metrics"

    id = Column(String, primary_key=True, default=lambda: str(uuid_module.uuid4()))
    campaign_id = Column(String, ForeignKey("campaigns.id"))
    date = Column(DateTime, index=True)
    impressions = Column(Integer)
    clicks = Column(Integer)
    conversions = Column(Integer)
    ctr = Column(Float)  # Click-through rate
    cpc = Column(Float)  # Cost per click
    roi = Column(Float, nullable=True)  # Return on investment
    spend = Column(Float)
    revenue = Column(Float, nullable=True)


class Audience(Base, TimestampMixin, TenantMixin):
    """Target audience segment."""

    __tablename__ = "audiences"

    id = Column(String, primary_key=True, default=lambda: str(uuid_module.uuid4()))
    name = Column(String)
    description = Column(String, nullable=True)
    created_by = Column(String, ForeignKey("users.id"))
    size = Column(Integer)
    criteria = Column(JSON)  # Segmentation criteria
    tags = Column(JSON)


class Email(Base, TimestampMixin, TenantMixin):
    """Marketing email template."""

    __tablename__ = "emails"

    id = Column(String, primary_key=True, default=lambda: str(uuid_module.uuid4()))
    campaign_id = Column(String, ForeignKey("campaigns.id"))
    subject = Column(String)
    body = Column(String)
    sent_count = Column(Integer, default=0)
    open_count = Column(Integer, default=0)
    click_count = Column(Integer, default=0)
    unsubscribe_count = Column(Integer, default=0)
    created_by = Column(String, ForeignKey("users.id"))
