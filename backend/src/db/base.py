"""Database Models Base Classes"""

from sqlalchemy import Column, DateTime, String, func
from sqlalchemy.orm import declarative_base
from datetime import datetime

Base = declarative_base()


class TimestampMixin:
    """Mixin for automatic timestamp tracking"""
    created_at = Column(DateTime, default=func.now(), nullable=False)
    updated_at = Column(DateTime, default=func.now(), onupdate=func.now(), nullable=False)


class TenantMixin:
    """Mixin for multi-tenant models"""
    tenant_id = Column(String(36), nullable=False, index=True)
