"""Workflow Routes"""

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from typing import Dict, Any

from src.auth.deps import require_permission, get_current_user
from src.auth.models import User
from src.db.session import get_db
from src.workflow.engine import WorkflowEngine
from src.workflow.models import Workflow, WorkflowType

router = APIRouter()


class WorkflowTriggerRequest(BaseModel):
    """Trigger workflow request."""
    workflow_type: str
    input_data: Dict[str, Any]
    approval_required: bool = False


@router.get("/recent")
async def list_recent_workflows(
    limit: int = 40,
    current_user: User = Depends(require_permission("workflow:trigger:create")),
    db: AsyncSession = Depends(get_db),
):
    """Tenant-scoped classic workflows (Workflow table), newest first."""
    lim = max(1, min(limit, 100))
    stmt = (
        select(Workflow)
        .where(Workflow.tenant_id == current_user.tenant_id)
        .order_by(Workflow.triggered_at.desc())
        .limit(lim)
    )
    res = await db.execute(stmt)
    rows = res.scalars().all()
    return {
        "items": [
            {
                "id": w.id,
                "name": w.name,
                "workflow_type": w.workflow_type,
                "status": w.status,
                "current_step": w.current_step,
                "approval_required": w.approval_required,
                "triggered_at": w.triggered_at.isoformat() if w.triggered_at else None,
                "completed_at": w.completed_at.isoformat() if w.completed_at else None,
                "error_message": (w.error_message or "")[:500] or None,
            }
            for w in rows
        ]
    }


@router.post("/trigger")
async def trigger_workflow(
    request: WorkflowTriggerRequest,
    current_user: User = Depends(require_permission("workflow:trigger:create")),
    db: AsyncSession = Depends(get_db)
):
    """Trigger a new workflow."""
    workflow = await WorkflowEngine.create_workflow(
        tenant_id=current_user.tenant_id,
        name=f"Workflow-{request.workflow_type}",
        workflow_type=request.workflow_type,
        triggered_by=str(current_user.id),
        input_data=request.input_data,
        steps=[
            {"name": "process", "type": "task"},
            {"name": "approval", "type": "approval", "approver_id": str(current_user.id)} if request.approval_required else None
        ],
        approval_required=request.approval_required,
        db=db
    )
    await db.commit()
    return {"workflow_id": workflow.id, "status": workflow.status}


@router.get("/{workflow_id}/status")
async def get_workflow_status(
    workflow_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Get workflow status."""
    workflow = await db.get_or_404(__import__('src.workflow.models', fromlist=['Workflow']).Workflow, workflow_id)
    return {
        "id": workflow.id,
        "status": workflow.status,
        "current_step": workflow.current_step,
        "approval_required": workflow.approval_required,
        "triggered_at": workflow.triggered_at.isoformat() if workflow.triggered_at else None
    }


@router.post("/{workflow_id}/approve")
async def approve_workflow(
    workflow_id: str,
    current_user: User = Depends(require_permission("workflow:approval:approve")),
    db: AsyncSession = Depends(get_db)
):
    """Approve pending workflow."""
    workflow = await WorkflowEngine.approve_workflow(
        workflow_id=workflow_id,
        approved_by=str(current_user.id),
        approval_notes="Approved",
        db=db
    )
    await db.commit()
    return {"workflow_id": workflow.id, "status": workflow.status}


@router.post("/{workflow_id}/reject")
async def reject_workflow(
    workflow_id: str,
    reason: str = "Rejected",
    current_user: User = Depends(require_permission("workflow:approval:reject")),
    db: AsyncSession = Depends(get_db)
):
    """Reject pending workflow."""
    workflow = await WorkflowEngine.reject_workflow(
        workflow_id=workflow_id,
        rejected_by=str(current_user.id),
        rejection_reason=reason,
        db=db
    )
    await db.commit()
    return {"workflow_id": workflow.id, "status": workflow.status}


@router.get("/{workflow_id}/history")
async def get_workflow_history(
    workflow_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Get workflow audit trail."""
    audits = await WorkflowEngine.get_workflow_history(workflow_id, db)
    return [
        {
            "event_type": a.event_type,
            "timestamp": a.timestamp.isoformat() if a.timestamp else None,
            "actor_id": a.actor_id,
            "event_data": a.event_data
        }
        for a in audits
    ]
