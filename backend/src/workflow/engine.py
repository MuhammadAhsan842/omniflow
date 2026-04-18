"""Workflow execution engine using Temporal."""

from datetime import datetime, timedelta
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from typing import Dict, Any

from src.workflow.models import Workflow, WorkflowStep, ApprovalGate, WorkflowAudit, WorkflowStatus
from src.events.producer import publish_event, EventType


class WorkflowEngine:
    """Workflow orchestration and execution engine."""

    @staticmethod
    async def create_workflow(
        tenant_id: str,
        name: str,
        workflow_type: str,
        triggered_by: str,
        input_data: Dict[str, Any],
        steps: list,
        approval_required: bool = False,
        db: AsyncSession = None
    ) -> Workflow:
        """Create a new workflow instance."""
        workflow = Workflow(
            tenant_id=tenant_id,
            name=name,
            workflow_type=workflow_type,
            triggered_by=triggered_by,
            input_data=input_data,
            steps=steps,
            approval_required="true" if approval_required else "false",
            status="pending"
        )
        db.add(workflow)
        await db.flush()

        # Create audit entry
        audit = WorkflowAudit(
            tenant_id=tenant_id,
            workflow_id=workflow.id,
            event_type="started",
            actor_id=triggered_by,
            event_data={"workflow_type": workflow_type, "name": name}
        )
        db.add(audit)

        await publish_event(
            event_type=EventType.WORKFLOW_STARTED,
            tenant_id=tenant_id,
            user_id=triggered_by,
            data={
                "workflow_id": workflow.id,
                "workflow_type": workflow_type,
                "approval_required": approval_required
            }
        )

        return workflow

    @staticmethod
    async def execute_workflow_step(
        workflow_id: str,
        step_number: int,
        db: AsyncSession
    ) -> WorkflowStep:
        """Execute a single workflow step."""
        workflow = await db.get(Workflow, workflow_id)
        workflow.status = "running"

        # Create workflow step
        step_config = workflow.steps[step_number] if step_number < len(workflow.steps) else None
        if not step_config:
            raise ValueError("Invalid step number")

        step = WorkflowStep(
            tenant_id=workflow.tenant_id,
            workflow_id=workflow_id,
            step_number=step_number,
            step_name=step_config.get("name"),
            step_type=step_config.get("type"),
            status="running",
            started_at=datetime.utcnow()
        )
        db.add(step)
        await db.flush()

        # Execute based on step type
        if step_config.get("type") == "approval":
            workflow.status = "waiting_approval"
            await WorkflowEngine._create_approval_gate(workflow, step, db)
        elif step_config.get("type") == "task":
            # Execute task (e.g., send email, update database)
            step.output_data = {"status": "completed"}
            step.status = "completed"
            step.completed_at = datetime.utcnow()
        elif step_config.get("type") == "ai_agent":
            # Trigger AI agent
            step.status = "completed"
            step.output_data = {"agent_decision": "processed"}

        await db.flush()

        # Audit
        audit = WorkflowAudit(
            tenant_id=workflow.tenant_id,
            workflow_id=workflow_id,
            event_type="step_completed",
            event_data={"step": step_number, "step_name": step.step_name}
        )
        db.add(audit)

        return step

    @staticmethod
    async def _create_approval_gate(workflow: Workflow, step: WorkflowStep, db: AsyncSession):
        """Create approval gate for workflow step."""
        approval_gate = ApprovalGate(
            tenant_id=workflow.tenant_id,
            workflow_id=workflow.id,
            workflow_step_id=step.id,
            approver_id=workflow.steps[step.step_number].get("approver_id"),
            approval_deadline=datetime.utcnow() + timedelta(days=1)
        )
        db.add(approval_gate)

    @staticmethod
    async def approve_workflow(
        workflow_id: str,
        approved_by: str,
        approval_notes: str = None,
        db: AsyncSession = None
    ) -> Workflow:
        """Approve pending workflow."""
        workflow = await db.get(Workflow, workflow_id)
        workflow.status = "approved"
        workflow.approved_by = approved_by

        # Publish approval event
        await publish_event(
            event_type=EventType.WORKFLOW_APPROVED,
            tenant_id=workflow.tenant_id,
            user_id=approved_by,
            data={
                "workflow_id": workflow_id,
                "approval_notes": approval_notes
            }
        )

        # Create audit entry
        audit = WorkflowAudit(
            tenant_id=workflow.tenant_id,
            workflow_id=workflow_id,
            event_type="approved",
            actor_id=approved_by,
            event_data={"approval_notes": approval_notes}
        )
        db.add(audit)

        await db.flush()
        return workflow

    @staticmethod
    async def reject_workflow(
        workflow_id: str,
        rejected_by: str,
        rejection_reason: str,
        db: AsyncSession = None
    ) -> Workflow:
        """Reject pending workflow."""
        workflow = await db.get(Workflow, workflow_id)
        workflow.status = "rejected"
        workflow.rejection_reason = rejection_reason

        # Publish rejection event
        await publish_event(
            event_type=EventType.WORKFLOW_REJECTED,
            tenant_id=workflow.tenant_id,
            user_id=rejected_by,
            data={
                "workflow_id": workflow_id,
                "rejection_reason": rejection_reason
            }
        )

        # Create audit entry
        audit = WorkflowAudit(
            tenant_id=workflow.tenant_id,
            workflow_id=workflow_id,
            event_type="rejected",
            actor_id=rejected_by,
            event_data={"rejection_reason": rejection_reason}
        )
        db.add(audit)

        await db.flush()
        return workflow

    @staticmethod
    async def complete_workflow(
        workflow_id: str,
        output_data: Dict[str, Any] = None,
        db: AsyncSession = None
    ) -> Workflow:
        """Mark workflow as completed."""
        workflow = await db.get(Workflow, workflow_id)
        workflow.status = "completed"
        workflow.completed_at = datetime.utcnow()
        workflow.output_data = output_data or {}

        # Publish completion event
        await publish_event(
            event_type=EventType.WORKFLOW_COMPLETED,
            tenant_id=workflow.tenant_id,
            data={
                "workflow_id": workflow_id,
                "workflow_type": workflow.workflow_type,
                "output_data": output_data
            }
        )

        # Create audit entry
        audit = WorkflowAudit(
            tenant_id=workflow.tenant_id,
            workflow_id=workflow_id,
            event_type="completed",
            event_data={"output_data": output_data}
        )
        db.add(audit)

        await db.flush()
        return workflow

    @staticmethod
    async def get_workflow_history(workflow_id: str, db: AsyncSession) -> list[WorkflowAudit]:
        """Get complete audit trail for workflow."""
        stmt = select(WorkflowAudit).where(WorkflowAudit.workflow_id == workflow_id).order_by(WorkflowAudit.created_at.asc())
        result = await db.execute(stmt)
        return result.scalars().all()
