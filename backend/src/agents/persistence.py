"""Tenant-scoped Postgres: outcomes, thresholds, checkpoints, memory, tool audit (Timescale/pgvector-ready)."""

from __future__ import annotations

import hashlib
import logging
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Sequence, Tuple

from sqlalchemy import Boolean, Column, DateTime, Float, Integer, JSON, String, Text, case, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.db.base import Base

logger = logging.getLogger(__name__)


class AgentOutcome(Base):
    __tablename__ = "agent_outcomes"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    tenant_id = Column(String(36), nullable=False, index=True)
    correlation_id = Column(String(128), nullable=False, index=True)
    agent = Column(String(64), nullable=False, index=True)
    correct = Column(Boolean, nullable=False)
    recorded_at = Column(DateTime(timezone=True), server_default=func.now(), index=True)
    meta = Column(JSON, nullable=True)


class AgentThreshold(Base):
    __tablename__ = "agent_thresholds"

    tenant_id = Column(String(36), primary_key=True)
    agent = Column(String(64), primary_key=True)
    tau = Column(Float, nullable=False)
    accuracy_estimate = Column(Float, nullable=False)
    alpha_post = Column(Float, nullable=False, default=1.0)
    beta_post = Column(Float, nullable=False, default=1.0)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())


class OmniFlowCheckpoint(Base):
    __tablename__ = "omniflow_checkpoints"

    tenant_id = Column(String(36), primary_key=True)
    thread_id = Column(String(64), primary_key=True)
    state_json = Column(JSON, nullable=False)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())


class AgentDecisionMemory(Base):
    __tablename__ = "agent_decision_memory"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    tenant_id = Column(String(36), nullable=False, index=True)
    thread_id = Column(String(64), nullable=False, index=True)
    agent = Column(String(64), nullable=False, index=True)
    summary = Column(Text, nullable=False)
    embedding = Column(JSON, nullable=True)
    correlation_id = Column(String(128), nullable=True, index=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())


class AgentToolCallAudit(Base):
    """Every integration / MCP-style call (redacted fingerprint only)."""

    __tablename__ = "agent_tool_call_audit"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    tenant_id = Column(String(36), nullable=False, index=True)
    correlation_id = Column(String(128), nullable=True, index=True)
    agent = Column(String(64), nullable=False, index=True)
    tool_name = Column(String(128), nullable=False)
    ok = Column(Boolean, nullable=False)
    duration_ms = Column(Integer, nullable=False, default=0)
    args_fingerprint = Column(String(64), nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())


class HumanInterrupt(Base):
    """Persisted HITL gate: DAG pauses until approved/rejected via API."""

    __tablename__ = "human_interrupts"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    tenant_id = Column(String(36), nullable=False, index=True)
    thread_id = Column(String(64), nullable=False, index=True)
    correlation_id = Column(String(128), nullable=False, index=True)
    goal = Column(Text, nullable=False)
    plan_json = Column(JSON, nullable=False)
    step_results_json = Column(JSON, nullable=False)
    interrupt_step_id = Column(String(64), nullable=False)
    status = Column(String(24), nullable=False, default="pending", index=True)
    resolution_note = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    resolved_at = Column(DateTime(timezone=True), nullable=True)


AGENT_TABLES = [
    AgentOutcome.__table__,
    AgentThreshold.__table__,
    OmniFlowCheckpoint.__table__,
    AgentDecisionMemory.__table__,
    AgentToolCallAudit.__table__,
    HumanInterrupt.__table__,
]


async def ensure_agent_tables(engine) -> None:
    async with engine.begin() as conn:
        await conn.run_sync(
            lambda sync_conn: Base.metadata.create_all(sync_conn, tables=AGENT_TABLES)
        )


async def try_enable_pgvector(engine) -> None:
    """Best-effort pgvector column; no-op on SQLite or missing extension."""
    from sqlalchemy import text

    from src.config import settings

    url = settings.DATABASE_URL.lower()
    if "sqlite" in url or "postgresql" not in url:
        return
    try:
        async with engine.begin() as conn:
            await conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
            await conn.execute(
                text(
                    "ALTER TABLE agent_decision_memory "
                    "ADD COLUMN IF NOT EXISTS embedding_vector vector(1536)"
                )
            )
    except Exception as e:
        logger.info("pgvector extension/column skipped: %s", e)


async def record_outcome(
    session: AsyncSession,
    *,
    tenant_id: str,
    correlation_id: str,
    agent: str,
    correct: bool,
    metadata: Optional[Dict[str, Any]] = None,
) -> None:
    # Own session — an independent audit transaction. Parallel agent steps
    # share one run session; writing audit rows through it corrupts its flush
    # state (intermittent "add() during flush" → 500). A separate short
    # transaction is also correct: audit must survive a run-level rollback.
    from src.db.session import async_session

    async with async_session() as s:
        s.add(
            AgentOutcome(
                tenant_id=tenant_id,
                correlation_id=correlation_id,
                agent=agent,
                correct=correct,
                meta=metadata or {},
            )
        )
        await s.commit()


async def log_tool_call(
    session: AsyncSession,
    *,
    tenant_id: str,
    agent: str,
    tool_name: str,
    ok: bool,
    duration_ms: int,
    args_preview: str = "",
    correlation_id: Optional[str] = None,
) -> None:
    fp = hashlib.sha256(args_preview.encode("utf-8", errors="replace")).hexdigest()[:16]
    # Own session — parallel agent steps call this concurrently during a wave;
    # writing through the shared run session interleaves with its flush and
    # corrupts the transaction (root cause of the intermittent run 500s).
    from src.db.session import async_session

    async with async_session() as s:
        s.add(
            AgentToolCallAudit(
                tenant_id=tenant_id,
                correlation_id=correlation_id,
                agent=agent,
                tool_name=tool_name,
                ok=ok,
                duration_ms=duration_ms,
                args_fingerprint=fp,
            )
        )
        await s.commit()


async def window_success_fail(
    session: AsyncSession, tenant_id: str, agent: str, days: int
) -> Tuple[int, int]:
    cutoff = datetime.now(timezone.utc) - timedelta(days=days)
    stmt = select(
        func.sum(case((AgentOutcome.correct.is_(True), 1), else_=0)).label("succ"),
        func.sum(case((AgentOutcome.correct.is_(False), 1), else_=0)).label("fail"),
    ).where(
        AgentOutcome.tenant_id == tenant_id,
        AgentOutcome.agent == agent,
        AgentOutcome.recorded_at >= cutoff,
    )
    res = await session.execute(stmt)
    row = res.one()
    return int(row.succ or 0), int(row.fail or 0)


async def get_threshold_row(
    session: AsyncSession, tenant_id: str, agent: str
) -> Optional[AgentThreshold]:
    return await session.get(AgentThreshold, (tenant_id, agent))


async def upsert_threshold(
    session: AsyncSession,
    *,
    tenant_id: str,
    agent: str,
    tau: float,
    accuracy_estimate: float,
    alpha_post: float,
    beta_post: float,
) -> None:
    existing = await session.get(AgentThreshold, (tenant_id, agent))
    if existing:
        existing.tau = tau
        existing.accuracy_estimate = accuracy_estimate
        existing.alpha_post = alpha_post
        existing.beta_post = beta_post
    else:
        session.add(
            AgentThreshold(
                tenant_id=tenant_id,
                agent=agent,
                tau=tau,
                accuracy_estimate=accuracy_estimate,
                alpha_post=alpha_post,
                beta_post=beta_post,
            )
        )
    await session.commit()


async def refresh_all_thresholds_empirical_bayes(
    session: AsyncSession,
    *,
    tenant_id: str,
    window_days: int,
    prior_alpha: float = 8.0,
    prior_beta: float = 2.0,
) -> Dict[str, Any]:
    from src.agents.metrics_math import posterior_accuracy_and_tau

    agents = ["talent", "finance", "growth", "market", "insight"]
    report: Dict[str, Any] = {}
    for agent in agents:
        succ, fail = await window_success_fail(session, tenant_id, agent, window_days)
        acc_hat, tau, a_post, b_post = posterior_accuracy_and_tau(
            succ, fail, prior_alpha=prior_alpha, prior_beta=prior_beta
        )
        await upsert_threshold(
            session,
            tenant_id=tenant_id,
            agent=agent,
            tau=tau,
            accuracy_estimate=acc_hat,
            alpha_post=a_post,
            beta_post=b_post,
        )
        report[agent] = {
            "successes": succ,
            "failures": fail,
            "accuracy_estimate": acc_hat,
            "tau": tau,
        }
    return report


async def get_accuracy_for_agent(
    session: AsyncSession, tenant_id: str, agent: str, window_days: int
) -> float:
    succ, fail = await window_success_fail(session, tenant_id, agent, window_days)
    if succ + fail == 0:
        row = await get_threshold_row(session, tenant_id, agent)
        if row:
            return float(row.accuracy_estimate)
        return 0.94
    return succ / (succ + fail)


async def get_tau_for_agent(
    session: AsyncSession, tenant_id: str, agent: str, window_days: int
) -> float:
    row = await get_threshold_row(session, tenant_id, agent)
    if row:
        return float(row.tau)
    succ, fail = await window_success_fail(session, tenant_id, agent, window_days)
    from src.agents.metrics_math import posterior_accuracy_and_tau

    _, tau, _, _ = posterior_accuracy_and_tau(succ, fail)
    return tau


async def should_interrupt_from_db(
    session: AsyncSession,
    tenant_id: str,
    agent: str,
    task_risk: float,
    window_days: int,
) -> bool:
    A = await get_accuracy_for_agent(session, tenant_id, agent, window_days)
    tau = await get_tau_for_agent(session, tenant_id, agent, window_days)
    return task_risk * (1 - A) >= tau


async def save_checkpoint(
    session: AsyncSession, tenant_id: str, thread_id: str, state: Dict[str, Any]
) -> None:
    existing = await session.get(OmniFlowCheckpoint, (tenant_id, thread_id))
    if existing:
        existing.state_json = state
    else:
        session.add(
            OmniFlowCheckpoint(tenant_id=tenant_id, thread_id=thread_id, state_json=state)
        )
    await session.commit()


async def load_checkpoint(
    session: AsyncSession, tenant_id: str, thread_id: str
) -> Optional[Dict[str, Any]]:
    row = await session.get(OmniFlowCheckpoint, (tenant_id, thread_id))
    if row:
        return dict(row.state_json)
    return None


async def store_decision_embedding(
    session: AsyncSession,
    *,
    tenant_id: str,
    thread_id: str,
    agent: str,
    summary: str,
    embedding: Optional[List[float]],
    correlation_id: str,
) -> None:
    session.add(
        AgentDecisionMemory(
            tenant_id=tenant_id,
            thread_id=thread_id,
            agent=agent,
            summary=summary[:8000],
            embedding=embedding,
            correlation_id=correlation_id,
        )
    )
    await session.commit()


async def retrieve_recent_thread_memory(
    session: AsyncSession,
    *,
    tenant_id: str,
    thread_id: str,
    limit: int = 8,
) -> List[str]:
    """Recent decision summaries on this thread (any domain), for short-term agent context."""
    if not thread_id:
        return []
    try:
        stmt = (
            select(AgentDecisionMemory.summary)
            .where(
                AgentDecisionMemory.tenant_id == tenant_id,
                AgentDecisionMemory.thread_id == thread_id,
            )
            .order_by(AgentDecisionMemory.created_at.desc())
            .limit(limit)
        )
        res = await session.execute(stmt)
        rows = res.scalars().all()
        return [str(s) for s in rows if s]
    except Exception:
        return []


async def retrieve_similar_summaries(
    session: AsyncSession,
    *,
    tenant_id: str,
    agent: str,
    query_embedding: Sequence[float],
    top_k: int = 5,
    tenant_wide: bool = False,
) -> List[str]:
    if not query_embedding:
        return []
    try:
        import numpy as np
    except ImportError:
        return []

    filters = [
        AgentDecisionMemory.tenant_id == tenant_id,
        AgentDecisionMemory.embedding.isnot(None),
    ]
    if not tenant_wide:
        filters.append(AgentDecisionMemory.agent == agent)
    stmt = (
        select(AgentDecisionMemory)
        .where(*filters)
        .order_by(AgentDecisionMemory.created_at.desc())
        .limit(250)
    )
    res = await session.execute(stmt)
    rows = res.scalars().all()
    q = np.array(list(query_embedding), dtype=float)
    qn = float(np.linalg.norm(q)) or 1.0
    scored: List[Tuple[float, str]] = []
    for row in rows:
        e = row.embedding
        if not e or not isinstance(e, list):
            continue
        v = np.array(e, dtype=float)
        vn = float(np.linalg.norm(v)) or 1.0
        sim = float(np.dot(q, v) / (qn * vn))
        scored.append((sim, row.summary))
    scored.sort(key=lambda x: -x[0])
    return [t for _, t in scored[:top_k]]


async def create_human_interrupt(
    session: AsyncSession,
    *,
    tenant_id: str,
    thread_id: str,
    correlation_id: str,
    goal: str,
    plan_dump: Dict[str, Any],
    step_results: Dict[str, Any],
    interrupt_step_id: str,
) -> str:
    """Persist a pending HITL gate; returns interrupt id."""
    row = HumanInterrupt(
        tenant_id=tenant_id,
        thread_id=thread_id,
        correlation_id=correlation_id,
        goal=goal[:32000],
        plan_json=plan_dump,
        step_results_json=step_results,
        interrupt_step_id=interrupt_step_id,
        status="pending",
    )
    session.add(row)
    try:
        await session.commit()
    except Exception:
        await session.rollback()
        raise
    await session.refresh(row)
    return str(row.id)


async def get_human_interrupt(
    session: AsyncSession, interrupt_id: str
) -> Optional[HumanInterrupt]:
    stmt = select(HumanInterrupt).where(HumanInterrupt.id == interrupt_id)
    res = await session.execute(stmt)
    return res.scalar_one_or_none()


async def list_pending_human_interrupts(
    session: AsyncSession,
    *,
    tenant_id: str,
    limit: int = 50,
    max_age_hours: Optional[int] = 168,
) -> List[HumanInterrupt]:
    """List pending HITL gates.

    `max_age_hours` (default 7 days) filters out abandoned interrupts whose
    parent run was never resumed — they accumulate forever in long-lived
    tenants and pollute the Decision Inbox. Pass `None` to disable the cap.
    """
    conds = [
        HumanInterrupt.tenant_id == tenant_id,
        HumanInterrupt.status == "pending",
    ]
    if max_age_hours is not None and max_age_hours > 0:
        cutoff = datetime.now(timezone.utc) - timedelta(hours=int(max_age_hours))
        conds.append(HumanInterrupt.created_at >= cutoff)
    stmt = (
        select(HumanInterrupt)
        .where(*conds)
        .order_by(HumanInterrupt.created_at.desc())
        .limit(limit)
    )
    res = await session.execute(stmt)
    return list(res.scalars().all())


async def count_pending_human_interrupts(
    session: AsyncSession,
    *,
    tenant_id: str,
    max_age_hours: Optional[int] = 168,
) -> Dict[str, int]:
    """Counts split by fresh vs stale so the Decision Inbox can show truth."""
    base = [
        HumanInterrupt.tenant_id == tenant_id,
        HumanInterrupt.status == "pending",
    ]
    total_stmt = select(func.count()).select_from(HumanInterrupt).where(*base)
    total = (await session.execute(total_stmt)).scalar_one() or 0
    fresh = total
    if max_age_hours is not None and max_age_hours > 0:
        cutoff = datetime.now(timezone.utc) - timedelta(hours=int(max_age_hours))
        fresh_stmt = (
            select(func.count())
            .select_from(HumanInterrupt)
            .where(*base, HumanInterrupt.created_at >= cutoff)
        )
        fresh = (await session.execute(fresh_stmt)).scalar_one() or 0
    return {"total_pending": int(total), "fresh_pending": int(fresh), "stale_pending": int(total - fresh)}


async def mark_stale_human_interrupts(
    session: AsyncSession,
    *,
    tenant_id: str,
    older_than_hours: int = 168,
    resolution_note: Optional[str] = "auto-stale: parent run abandoned",
) -> int:
    """Bulk-mark abandoned `pending` interrupts as `stale`. Returns rows updated."""
    if older_than_hours <= 0:
        return 0
    cutoff = datetime.now(timezone.utc) - timedelta(hours=int(older_than_hours))
    stmt = select(HumanInterrupt).where(
        HumanInterrupt.tenant_id == tenant_id,
        HumanInterrupt.status == "pending",
        HumanInterrupt.created_at < cutoff,
    )
    rows = list((await session.execute(stmt)).scalars().all())
    if not rows:
        return 0
    now = datetime.now(timezone.utc)
    for r in rows:
        r.status = "stale"
        r.resolution_note = resolution_note
        r.resolved_at = now
    await session.commit()
    return len(rows)


async def resolve_human_interrupt(
    session: AsyncSession,
    interrupt_id: str,
    *,
    tenant_id: str,
    status: str,
    resolution_note: Optional[str] = None,
) -> bool:
    """Mark interrupt approved or rejected. Returns False if not found or wrong tenant."""
    row = await get_human_interrupt(session, interrupt_id)
    if row is None or row.tenant_id != tenant_id:
        return False
    if row.status != "pending":
        return False
    row.status = status
    row.resolution_note = resolution_note
    row.resolved_at = datetime.now(timezone.utc)
    await session.commit()
    return True

