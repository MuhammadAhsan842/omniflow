"""Workflow engine models."""

from datetime import datetime
from sqlalchemy import Column, String, JSON, DateTime, ForeignKey, Integer, Float
import enum
import uuid as uuid_module

from src.db.base import Base, TimestampMixin, TenantMixin


class WorkflowStatus(str, enum.Enum):
    """Workflow execution status."""
    PENDING = "pending"
    RUNNING = "running"
    WAITING_APPROVAL = "waiting_approval"
    APPROVED = "approved"
    REJECTED = "rejected"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class WorkflowType(str, enum.Enum):
    """Workflow type."""
    HIRING = "hiring"
    INVOICE_APPROVAL = "invoice_approval"
    PAYMENT_APPROVAL = "payment_approval"
    DEAL_CLOSURE = "deal_closure"
    CAMPAIGN_LAUNCH = "campaign_launch"
    CUSTOM = "custom"


class Workflow(Base, TimestampMixin, TenantMixin):
    """Workflow definition and execution."""

    __tablename__ = "workflows"

    id = Column(String, primary_key=True, default=lambda: str(uuid_module.uuid4()))
    name = Column(String, index=True)
    workflow_type = Column(String)
    description = Column(String, nullable=True)
    status = Column(String, default="pending")
    triggered_by = Column(String, ForeignKey("users.id"))
    triggered_at = Column(DateTime, default=datetime.utcnow)
    started_at = Column(DateTime, nullable=True)
    completed_at = Column(DateTime, nullable=True)
    input_data = Column(JSON)
    output_data = Column(JSON, nullable=True)
    steps = Column(JSON)  # Workflow steps/tasks
    current_step = Column(Integer, default=0)
    approval_required = Column(String, default="false")
    approved_by = Column(String, ForeignKey("users.id"), nullable=True)
    rejection_reason = Column(String, nullable=True)
    error_message = Column(String, nullable=True)


class WorkflowStep(Base, TimestampMixin, TenantMixin):
    """Individual workflow step/task."""

    __tablename__ = "workflow_steps"

    id = Column(String, primary_key=True, default=lambda: str(uuid_module.uuid4()))
    workflow_id = Column(String, ForeignKey("workflows.id"))
    step_number = Column(Integer)
    step_name = Column(String)
    step_type = Column(String)  # task, approval, decision, ai_agent, integration
    status = Column(String, default="pending")
    input_data = Column(JSON, nullable=True)
    output_data = Column(JSON, nullable=True)
    assigned_to = Column(String, ForeignKey("users.id"), nullable=True)
    started_at = Column(DateTime, nullable=True)
    completed_at = Column(DateTime, nullable=True)
    retry_count = Column(Integer, default=0)
    max_retries = Column(Integer, default=3)
    error_message = Column(String, nullable=True)


class ApprovalGate(Base, TimestampMixin, TenantMixin):
    """Human approval gate for workflows."""

    __tablename__ = "approval_gates"

    id = Column(String, primary_key=True, default=lambda: str(uuid_module.uuid4()))
    workflow_id = Column(String, ForeignKey("workflows.id"))
    workflow_step_id = Column(String, ForeignKey("workflow_steps.id"))
    approver_id = Column(String, ForeignKey("users.id"))
    required_approval = Column(String, default="true")
    approval_deadline = Column(DateTime)
    approved_at = Column(DateTime, nullable=True)
    rejected_at = Column(DateTime, nullable=True)
    approval_notes = Column(String, nullable=True)
    rejection_reason = Column(String, nullable=True)


class WorkflowAudit(Base, TimestampMixin, TenantMixin):
    """Complete audit trail of workflow execution."""

    __tablename__ = "workflow_audits"

    id = Column(String, primary_key=True, default=lambda: str(uuid_module.uuid4()))
    workflow_id = Column(String, ForeignKey("workflows.id"))
    event_type = Column(String)  # started, step_completed, approval_requested, approved, rejected, failed, completed
    actor_id = Column(String, ForeignKey("users.id"), nullable=True)
    event_data = Column(JSON)
    timestamp = Column(DateTime, default=datetime.utcnow)
