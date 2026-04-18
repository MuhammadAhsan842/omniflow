"""Persistence and orchestration for Omni platform workflows."""

from __future__ import annotations

import logging
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from sqlalchemy import and_, desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.config import settings
from src.events.producer import EventType, publish_event
from src.workflow.omni_dsl import WorkflowGraph
from src.workflow.omni_executor import OmniExecutor
from src.workflow.omni_models import (
    OmniComment,
    OmniCommentThread,
    OmniEntityLink,
    OmniInAppNotification,
    OmniLineageEdge,
    OmniSLAEvent,
    OmniWorkflowDefinition,
    OmniWorkflowRun,
)

logger = logging.getLogger(__name__)


async def publish_definition(
    session: AsyncSession,
    *,
    tenant_id: str,
    slug: str,
    dsl: Dict[str, Any],
    changelog: Optional[str] = None,
    created_by: Optional[str] = None,
) -> OmniWorkflowDefinition:
    """Create new immutable version; marks previous versions inactive."""
    stmt = (
        select(OmniWorkflowDefinition)
        .where(
            and_(
                OmniWorkflowDefinition.tenant_id == tenant_id,
                OmniWorkflowDefinition.slug == slug,
            )
        )
        .order_by(desc(OmniWorkflowDefinition.version))
        .limit(1)
    )
    res = await session.execute(stmt)
    prev = res.scalar_one_or_none()
    version = (prev.version + 1) if prev else 1
    if prev:
        prev.is_active = False
    wf = OmniWorkflowDefinition(
        tenant_id=tenant_id,
        slug=slug,
        version=version,
        parent_version_id=prev.id if prev else None,
        dsl_json=dsl,
        changelog=changelog,
        is_active=True,
        created_by=created_by,
    )
    session.add(wf)
    await session.flush()
    return wf


async def rollback_definition(
    session: AsyncSession,
    *,
    tenant_id: str,
    slug: str,
    target_version: int,
) -> Optional[OmniWorkflowDefinition]:
    """One-click rollback: activate target version, deactivate others."""
    stmt = select(OmniWorkflowDefinition).where(
        and_(
            OmniWorkflowDefinition.tenant_id == tenant_id,
            OmniWorkflowDefinition.slug == slug,
            OmniWorkflowDefinition.version == target_version,
        )
    )
    res = await session.execute(stmt)
    target = res.scalar_one_or_none()
    if not target:
        return None
    stmt_all = select(OmniWorkflowDefinition).where(
        and_(OmniWorkflowDefinition.tenant_id == tenant_id, OmniWorkflowDefinition.slug == slug)
    )
    res_all = await session.execute(stmt_all)
    for row in res_all.scalars().all():
        row.is_active = row.id == target.id
    await session.flush()
    return target


async def get_active_definition(
    session: AsyncSession, *, tenant_id: str, slug: str
) -> Optional[OmniWorkflowDefinition]:
    stmt = select(OmniWorkflowDefinition).where(
        and_(
            OmniWorkflowDefinition.tenant_id == tenant_id,
            OmniWorkflowDefinition.slug == slug,
            OmniWorkflowDefinition.is_active.is_(True),
        )
    )
    res = await session.execute(stmt)
    return res.scalar_one_or_none()


async def list_definition_versions(
    session: AsyncSession, *, tenant_id: str, slug: str
) -> List[OmniWorkflowDefinition]:
    stmt = (
        select(OmniWorkflowDefinition)
        .where(
            and_(
                OmniWorkflowDefinition.tenant_id == tenant_id,
                OmniWorkflowDefinition.slug == slug,
            )
        )
        .order_by(desc(OmniWorkflowDefinition.version))
    )
    res = await session.execute(stmt)
    return list(res.scalars().all())


async def run_workflow(
    session: AsyncSession,
    *,
    tenant_id: str,
    definition: OmniWorkflowDefinition,
    input_data: Optional[Dict[str, Any]] = None,
    user_id: Optional[str] = None,
) -> OmniWorkflowRun:
    graph = WorkflowGraph.model_validate(definition.dsl_json)
    state = dict(input_data or {})
    trace: List[Dict[str, Any]] = []

    run = OmniWorkflowRun(
        tenant_id=tenant_id,
        definition_id=definition.id,
        status="running",
        input_json=input_data,
        state_json=state,
        trace_json=[],
        started_by=user_id,
    )
    session.add(run)
    await session.flush()

    async def on_sla_breach(node_id: str, escalation: str, ctx: Dict[str, Any]) -> None:
        ev = OmniSLAEvent(
            tenant_id=tenant_id,
            run_id=run.id,
            node_id=node_id,
            deadline_at=None,
            breached_at=datetime.now(timezone.utc),
            escalation_target=str(escalation)[:256] if escalation else None,
            payload_json={"run_id": run.id},
        )
        session.add(ev)
        await session.flush()
        await publish_event(
            EventType.SLA_BREACHED,
            tenant_id=tenant_id,
            user_id=user_id,
            data={
                "workflow_run_id": run.id,
                "node_id": node_id,
                "escalation_target": escalation,
            },
        )

    ex = OmniExecutor(
        graph,
        state=state,
        trace=trace,
        on_sla_breach=on_sla_breach,
        sla_context={"run_id": run.id, "tenant_id": tenant_id},
        tenant_id=tenant_id,
        prefer_redis_wait=settings.OMNI_WAIT_EVENT_REDIS,
    )
    try:
        out = await ex.run()
        run.state_json = out["state"]
        run.trace_json = out["trace"]
        run.status = "completed"
        run.completed_at = datetime.now(timezone.utc)
    except Exception as e:
        logger.exception("Omni workflow run failed")
        run.status = "failed"
        run.error_message = str(e)[:8000]
        run.trace_json = trace
        run.state_json = state
        run.completed_at = datetime.now(timezone.utc)

    await session.flush()
    return run


async def add_comment(
    session: AsyncSession,
    *,
    tenant_id: str,
    context_type: str,
    context_id: str,
    author_id: str,
    body: str,
    mention_user_ids: Optional[List[str]] = None,
    urgency: str = "normal",
) -> OmniComment:
    stmt = select(OmniCommentThread).where(
        and_(
            OmniCommentThread.tenant_id == tenant_id,
            OmniCommentThread.context_type == context_type,
            OmniCommentThread.context_id == context_id,
        )
    )
    res = await session.execute(stmt)
    th = res.scalar_one_or_none()
    if not th:
        th = OmniCommentThread(
            tenant_id=tenant_id,
            context_type=context_type,
            context_id=context_id,
            title=None,
        )
        session.add(th)
        await session.flush()
    c = OmniComment(
        tenant_id=tenant_id,
        thread_id=th.id,
        author_id=author_id,
        body=body,
        mention_user_ids=mention_user_ids or [],
        urgency=urgency,
    )
    session.add(c)
    await session.flush()
    for uid in mention_user_ids or []:
        if not uid or str(uid) == str(author_id):
            continue
        session.add(
            OmniInAppNotification(
                id=str(uuid.uuid4()),
                tenant_id=tenant_id,
                user_id=str(uid),
                kind="mention",
                title="You were mentioned in a comment",
                body=(body or "")[:4000],
                read_at=None,
                ref_json={
                    "comment_id": c.id,
                    "thread_id": th.id,
                    "context_type": context_type,
                    "context_id": context_id,
                    "author_id": author_id,
                    "urgency": urgency,
                },
            )
        )
    return c


async def upsert_entity_link(
    session: AsyncSession,
    *,
    tenant_id: str,
    canonical_type: str,
    canonical_id: str,
    system: str,
    external_type: str,
    external_id: str,
    meta: Optional[Dict[str, Any]] = None,
) -> OmniEntityLink:
    link = OmniEntityLink(
        tenant_id=tenant_id,
        canonical_type=canonical_type,
        canonical_id=canonical_id,
        system=system,
        external_type=external_type,
        external_id=external_id,
        meta_json=meta,
    )
    session.add(link)
    await session.flush()
    return link


async def append_lineage(
    session: AsyncSession,
    *,
    tenant_id: str,
    run_id: Optional[str],
    source_system: str,
    source_ref: str,
    target_system: str,
    target_ref: str,
    transform: Optional[str] = None,
    actor_id: Optional[str] = None,
) -> OmniLineageEdge:
    edge = OmniLineageEdge(
        tenant_id=tenant_id,
        run_id=run_id,
        source_system=source_system,
        source_ref=source_ref,
        target_system=target_system,
        target_ref=target_ref,
        transform=transform,
        actor_id=actor_id,
    )
    session.add(edge)
    await session.flush()
    return edge


__all__ = [
    "publish_definition",
    "rollback_definition",
    "get_active_definition",
    "list_definition_versions",
    "run_workflow",
    "add_comment",
    "upsert_entity_link",
    "append_lineage",
]
