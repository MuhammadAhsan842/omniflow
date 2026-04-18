"""Finance module models."""

from datetime import datetime
from sqlalchemy import Column, String, Integer, Float, DateTime, ForeignKey, JSON, Boolean
import enum
import uuid as uuid_module

from src.db.base import Base, TimestampMixin, TenantMixin


class InvoiceStatus(str, enum.Enum):
    """Invoice status enum."""
    DRAFT = "draft"
    SENT = "sent"
    VIEWED = "viewed"
    PARTIALLY_PAID = "partially_paid"
    PAID = "paid"
    OVERDUE = "overdue"
    CANCELLED = "cancelled"


class PaymentStatus(str, enum.Enum):
    """Payment status enum."""
    PENDING = "pending"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"
    REFUNDED = "refunded"


class Invoice(Base, TimestampMixin, TenantMixin):
    """Invoice record."""

    __tablename__ = "invoices"

    id = Column(String, primary_key=True, default=lambda: str(uuid_module.uuid4()))
    invoice_number = Column(String, unique=True, index=True)
    client_name = Column(String)
    client_email = Column(String)
    amount = Column(Float)
    currency = Column(String, default="USD")
    status = Column(String, default="draft")
    issue_date = Column(DateTime, default=datetime.utcnow)
    due_date = Column(DateTime)
    paid_date = Column(DateTime, nullable=True)
    payment_terms = Column(String)  # net_30, net_60, due_on_receipt
    description = Column(String)
    line_items = Column(JSON)  # List of {description, quantity, unit_price, amount}
    notes = Column(String, nullable=True)
    created_by = Column(String, ForeignKey("users.id"))


class Payment(Base, TimestampMixin, TenantMixin):
    """Payment record."""

    __tablename__ = "payments"

    id = Column(String, primary_key=True, default=lambda: str(uuid_module.uuid4()))
    invoice_id = Column(String, ForeignKey("invoices.id"))
    amount = Column(Float)
    currency = Column(String, default="USD")
    status = Column(String, default="pending")
    payment_method = Column(String)  # credit_card, bank_transfer, check, other
    transaction_id = Column(String, nullable=True)
    payment_date = Column(DateTime)
    processed_date = Column(DateTime, nullable=True)
    notes = Column(String, nullable=True)
    created_by = Column(String, ForeignKey("users.id"))
    approved_by = Column(String, ForeignKey("users.id"), nullable=True)


class FinancialReport(Base, TimestampMixin, TenantMixin):
    """Financial report."""

    __tablename__ = "financial_reports"

    id = Column(String, primary_key=True, default=lambda: str(uuid_module.uuid4()))
    report_type = Column(String)  # revenue, expense, profit_loss, cash_flow
    period_start = Column(DateTime)
    period_end = Column(DateTime)
    total_revenue = Column(Float)
    total_expenses = Column(Float)
    net_profit = Column(Float, nullable=True)
    cash_flow = Column(Float, nullable=True)
    generated_by = Column(String, ForeignKey("users.id"))
    data = Column(JSON)  # Detailed report data
