"""Dashboard service for KPIs and metrics."""

import logging
from datetime import datetime, timedelta
from typing import Any, Dict, Optional

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.modules.dashboard.models import ActivityLog
from src.modules.dashboard.schema_snapshot import (
    build_data_plane_payload,
    take_schema_snapshot,
)
from src.modules.finance.service import FinanceService
from src.modules.talent.service import TalentService
from src.workflow.models import Workflow

logger = logging.getLogger(__name__)


def _pct_change(recent: int, prior: int) -> Optional[float]:
    """Percent change recent vs prior window; None when both are zero (no signal)."""
    if recent == 0 and prior == 0:
        return None
    if prior == 0:
        return 100.0 if recent > 0 else 0.0
    return round((recent - prior) / prior * 100.0, 1)


class DashboardService:
    """Dashboard and analytics service."""
    
    @staticmethod
    async def calculate_kpis(tenant_id: str, db: AsyncSession) -> Dict[str, Any]:
        """Calculate all KPIs for dashboard."""
        tid = str(tenant_id)
        now = datetime.utcnow()
        d30 = now - timedelta(days=30)
        d60 = now - timedelta(days=60)

        schema_snapshot = await take_schema_snapshot(db)
        rd = schema_snapshot.get("readiness") or {}
        observability_events: list[str] = []

        if not schema_snapshot.get("ok"):
            observability_events.append("schema.snapshot_failed")
        if not rd.get("talent_metrics"):
            observability_events.append("talent.schema_incomplete")
        if not rd.get("finance_metrics"):
            observability_events.append("finance.schema_incomplete")
        if not rd.get("workflow_kpis"):
            observability_events.append("workflow.schema_missing")
        if not rd.get("activity_counters"):
            observability_events.append("activity.schema_missing")

        talent_metrics = await TalentService.get_candidate_metrics(tid, db)
        finance_metrics = await FinanceService.get_financial_metrics(tid, db)

        active_workflows = 0
        completed_workflows = 0
        activity_total = 0
        n_wf_recent = n_wf_prior = 0
        n_done_recent = n_done_prior = 0
        n_act_recent = n_act_prior = 0

        workflow_attempted = False
        workflow_ok = False
        if rd.get("workflow_kpis"):
            workflow_attempted = True
            try:
                active_wf = await db.execute(
                    select(func.count())
                    .select_from(Workflow)
                    .where(
                        Workflow.tenant_id == tid,
                        Workflow.status.in_(["pending", "running", "waiting_approval"]),
                    )
                )
                active_workflows = int(active_wf.scalar() or 0)

                done_wf = await db.execute(
                    select(func.count())
                    .select_from(Workflow)
                    .where(Workflow.tenant_id == tid, Workflow.status == "completed")
                )
                completed_workflows = int(done_wf.scalar() or 0)

                wf_ts = func.coalesce(Workflow.completed_at, Workflow.updated_at)

                wf_created_recent = await db.execute(
                    select(func.count())
                    .select_from(Workflow)
                    .where(Workflow.tenant_id == tid, Workflow.created_at >= d30)
                )
                wf_created_prior = await db.execute(
                    select(func.count())
                    .select_from(Workflow)
                    .where(
                        Workflow.tenant_id == tid,
                        Workflow.created_at >= d60,
                        Workflow.created_at < d30,
                    )
                )
                n_wf_recent = int(wf_created_recent.scalar() or 0)
                n_wf_prior = int(wf_created_prior.scalar() or 0)

                completed_recent = await db.execute(
                    select(func.count())
                    .select_from(Workflow)
                    .where(
                        Workflow.tenant_id == tid,
                        Workflow.status == "completed",
                        wf_ts >= d30,
                    )
                )
                completed_prior = await db.execute(
                    select(func.count())
                    .select_from(Workflow)
                    .where(
                        Workflow.tenant_id == tid,
                        Workflow.status == "completed",
                        wf_ts >= d60,
                        wf_ts < d30,
                    )
                )
                n_done_recent = int(completed_recent.scalar() or 0)
                n_done_prior = int(completed_prior.scalar() or 0)
                workflow_ok = True
            except Exception as e:
                observability_events.append("workflow.query_exception")
                logger.warning(
                    "omniflow.kpi.data_plane segment=workflow tenant=%s error=%s",
                    tid[:12],
                    e,
                )

        activity_attempted = False
        activity_ok = False
        if rd.get("activity_counters"):
            activity_attempted = True
            try:
                act_ct = await db.execute(
                    select(func.count()).select_from(ActivityLog).where(ActivityLog.tenant_id == tid)
                )
                activity_total = int(act_ct.scalar() or 0)

                act_recent_q = await db.execute(
                    select(func.count())
                    .select_from(ActivityLog)
                    .where(ActivityLog.tenant_id == tid, ActivityLog.created_at >= d30)
                )
                act_prior_q = await db.execute(
                    select(func.count())
                    .select_from(ActivityLog)
                    .where(
                        ActivityLog.tenant_id == tid,
                        ActivityLog.created_at >= d60,
                        ActivityLog.created_at < d30,
                    )
                )
                n_act_recent = int(act_recent_q.scalar() or 0)
                n_act_prior = int(act_prior_q.scalar() or 0)
                activity_ok = True
            except Exception as e:
                observability_events.append("activity.query_exception")
                logger.warning(
                    "omniflow.kpi.data_plane segment=activity tenant=%s error=%s",
                    tid[:12],
                    e,
                )

        ai_tasks_completed = max(completed_workflows, activity_total)

        # Screening pass rate 0–1 from talent; fallback collection rate / 100 from finance
        acc_talent = float(talent_metrics.get("screening_pass_rate") or 0)
        if acc_talent > 0:
            agent_accuracy = min(0.999, max(0.0, acc_talent))
        else:
            cr = float(finance_metrics.get("collection_rate") or 0)
            agent_accuracy = min(0.999, max(0.0, cr / 100.0)) if cr > 0 else 0.0

        hours_saved = completed_workflows * 2 + activity_total // 10

        hrs_recent = n_done_recent * 2 + n_act_recent // 10
        hrs_prior = n_done_prior * 2 + n_act_prior // 10

        data_plane = build_data_plane_payload(
            schema_snapshot,
            workflow_attempted=workflow_attempted,
            workflow_ok=workflow_ok,
            activity_attempted=activity_attempted,
            activity_ok=activity_ok,
            observability_events=observability_events,
        )

        if data_plane.get("overall_signal") != "high":
            logger.info(
                "omniflow.observability type=kpi.data_plane tenant=%s signal=%s missing=%s events=%s",
                tid[:12],
                data_plane.get("overall_signal"),
                ",".join(data_plane.get("missing_tables") or []),
                "|".join(observability_events),
            )

        kpis = {
            "active_workflows": active_workflows,
            "ai_tasks_completed": ai_tasks_completed,
            "revenue_pipeline": finance_metrics.get("total_revenue", 0),
            "agent_accuracy": agent_accuracy,
            "hours_saved": hours_saved,
            "talent_metrics": talent_metrics,
            "finance_metrics": finance_metrics,
            # Trend vs prior 30d (rolling windows); active_workflows uses new-run volume proxy
            "delta_active_workflows_pct": _pct_change(n_wf_recent, n_wf_prior),
            "delta_ai_tasks_pct": _pct_change(n_act_recent, n_act_prior),
            "delta_revenue_pipeline_pct": None,
            "delta_agent_accuracy_pct": None,
            "delta_hours_saved_pct": _pct_change(hrs_recent, hrs_prior),
            "data_plane": data_plane,
        }

        return kpis
    
    @staticmethod
    async def get_activity_feed(tenant_id: str, limit: int = 20, db: AsyncSession = None) -> list[ActivityLog]:
        """Get recent activity feed."""
        stmt = (
            select(ActivityLog)
            .where(ActivityLog.tenant_id == tenant_id)
            .order_by(ActivityLog.created_at.desc())
            .limit(limit)
        )
        result = await db.execute(stmt)
        return result.scalars().all()
    
    @staticmethod
    async def record_activity(
        tenant_id: str,
        user_id: str,
        action_type: str,
        resource_type: str,
        resource_id: str,
        description: str,
        details: dict = None,
        db: AsyncSession = None
    ) -> ActivityLog:
        """Record activity to feed."""
        activity = ActivityLog(
            tenant_id=tenant_id,
            user_id=user_id,
            action_type=action_type,
            resource_type=resource_type,
            resource_id=resource_id,
            description=description,
            details=details
        )
        db.add(activity)
        await db.flush()
        return activity
