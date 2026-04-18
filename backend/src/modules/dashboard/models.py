"""Dashboard models for KPIs and metrics."""

from datetime import datetime
from uuid import uuid4
from sqlalchemy import Column, String, Integer, Float, DateTime, ForeignKey, JSON
from sqlalchemy.orm import relationship
import uuid as uuid_module

from src.db.base import Base, TimestampMixin, TenantMixin


class DashboardKPI(Base, TimestampMixin, TenantMixin):
    """KPI metrics snapshot."""

    __tablename__ = "dashboard_kpis"

    id = Column(String, primary_key=True, default=lambda: str(uuid_module.uuid4()))
    kpi_name = Column(String, index=True)
    kpi_value = Column(Float)
    kpi_unit = Column(String)
    kpi_target = Column(Float, nullable=True)
    status = Column(String)  # on_track, at_risk, off_track
    trend = Column(String)  # up, down, stable
    # "metadata" is reserved on DeclarativeBase; map DB column name explicitly
    extra_metadata = Column("metadata", JSON, nullable=True)


class ActivityLog(Base, TimestampMixin, TenantMixin):
    """Activity feed entries."""

    __tablename__ = "activity_logs"

    id = Column(String, primary_key=True, default=lambda: str(uuid_module.uuid4()))
    user_id = Column(String, ForeignKey("users.id"), nullable=True)
    action_type = Column(String, index=True)  # created, updated, deleted, processed
    resource_type = Column(String)  # job, candidate, invoice, payment
    resource_id = Column(String)
    description = Column(String)
    details = Column(JSON, nullable=True)


class DashboardMetric(Base, TimestampMixin, TenantMixin):
    """Time-series metrics for analytics."""

    __tablename__ = "dashboard_metrics"

    id = Column(String, primary_key=True, default=lambda: str(uuid_module.uuid4()))
    metric_name = Column(String, index=True)
    metric_value = Column(Float)
    timestamp = Column(DateTime, default=datetime.utcnow, index=True)
    dimension = Column(String, nullable=True)  # For grouping (e.g., by module, user, status)
    tags = Column(JSON, nullable=True)
