"""Dashboard Routes"""

from typing import Any

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from src.db.session import get_db
from src.auth.deps import require_permission
from src.auth.models import User
from src.modules.dashboard.service import DashboardService

router = APIRouter()


class KPICard(BaseModel):
    """KPI Card data"""
    label: str
    value: int | float
    change_percent: float
    trend: str  # 'up' or 'down'


class DashboardResponse(BaseModel):
    """Dashboard response"""
    active_workflows: int
    ai_tasks_completed: int
    revenue_pipeline: float
    agent_accuracy: float
    hours_saved: int
    talent_metrics: dict
    finance_metrics: dict
    # Rolling 30d vs prior 30d; revenue/accuracy need time-series sources (optional null)
    delta_active_workflows_pct: float | None = None
    delta_ai_tasks_pct: float | None = None
    delta_revenue_pipeline_pct: float | None = None
    delta_agent_accuracy_pct: float | None = None
    delta_hours_saved_pct: float | None = None
    data_plane: dict[str, Any] = Field(
        default_factory=dict,
        description="Schema readiness + segment status for operators (see `schema_snapshot` module).",
    )


class ActivityItem(BaseModel):
    """Activity feed item"""
    timestamp: str
    action: str
    resource_type: str
    description: str
    user_name: str


@router.get("/kpis", response_model=DashboardResponse)
async def get_dashboard_kpis(
    current_user: User = Depends(require_permission("dashboard:kpis:view")),
    db: AsyncSession = Depends(get_db)
):
    """
    Get Command Center KPI cards
    
    Returns:
    - Active Workflows
    - AI Tasks Completed
    - Revenue Pipeline
    - Agent Accuracy
    - Hours Saved
    - Talent Metrics
    - Finance Metrics
    """
    kpis = await DashboardService.calculate_kpis(current_user.tenant_id, db)
    return kpis


@router.get("/activity-feed", response_model=list[ActivityItem])
async def get_activity_feed(
    limit: int = 50,
    current_user: User = Depends(require_permission("dashboard:activity:view")),
    db: AsyncSession = Depends(get_db)
):
    """Get cross-module activity feed"""
    activities = await DashboardService.get_activity_feed(current_user.tenant_id, limit, db)
    
    return [
        {
            "timestamp": a.created_at.isoformat(),
            "action": a.action_type,
            "resource_type": a.resource_type,
            "description": a.description,
            "user_name": f"User {a.user_id[:8]}"
        }
        for a in activities
    ]
