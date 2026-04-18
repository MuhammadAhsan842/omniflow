"""
Tenant-scoped NL → structured query → SQLAlchemy (allowlisted tables/columns only).

No raw SQL from the LLM; the model emits a StructuredQuery validated by Pydantic.
"""

from __future__ import annotations

import logging
from typing import Any, Dict, List, Literal, Optional, Sequence, Type, Union

from pydantic import BaseModel, Field
from sqlalchemy import Select, asc, desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.agents.llm_gateway import complete_with_tool_use
from src.agents.persistence import HumanInterrupt
from src.config import settings
from src.workflow.omni_models import (
    OmniSLAEvent,
    OmniWorkflowDefinition,
    OmniWorkflowRun,
)

logger = logging.getLogger(__name__)

# Copilot NL-query only reads OmniFlow Postgres allowlists — not external CRM APIs.
_CRM_NL_MARKERS: tuple[str, ...] = (
    "twenty crm",
    "twenty ",
    " twenty",
    "salesforce",
    "hubspot",
    "pipedrive",
    "crm query",
    "crm data",
    "from crm",
    "rest/companies",
    "rest/people",
    "company accounts",
    "pipeline arr",
    "open opportunity",
    "deal stage",
    "contacts from",
    "accounts from",
)


def _question_targets_external_crm(question: str) -> bool:
    q = (question or "").lower()
    return any(m in q for m in _CRM_NL_MARKERS)


class QueryFilter(BaseModel):
    column: str
    op: Literal["eq", "ne", "in", "like", "gt", "lt", "gte", "lte"]
    value: Union[str, int, float, bool, List[str], None]


class StructuredQuery(BaseModel):
    table: Literal[
        "omni_workflow_runs",
        "human_interrupts",
        "omni_workflow_definitions",
        "omni_sla_events",
    ]
    columns: List[str] = Field(..., min_length=1, max_length=32)
    filters: List[QueryFilter] = Field(default_factory=list)
    limit: int = Field(default=50, ge=1, le=500)
    order_by: Optional[str] = None
    order_desc: bool = True


TABLE_MODELS: Dict[str, Type] = {
    "omni_workflow_runs": OmniWorkflowRun,
    "human_interrupts": HumanInterrupt,
    "omni_workflow_definitions": OmniWorkflowDefinition,
    "omni_sla_events": OmniSLAEvent,
}

ALLOWED_COLUMNS: Dict[str, frozenset] = {
    "omni_workflow_runs": frozenset(
        {
            "id",
            "tenant_id",
            "definition_id",
            "status",
            "error_message",
            "started_by",
            "completed_at",
            "created_at",
            "updated_at",
        }
    ),
    "human_interrupts": frozenset(
        {
            "id",
            "tenant_id",
            "thread_id",
            "correlation_id",
            "status",
            "interrupt_step_id",
            "created_at",
            "resolved_at",
        }
    ),
    "omni_workflow_definitions": frozenset(
        {
            "id",
            "tenant_id",
            "slug",
            "version",
            "is_active",
            "created_at",
            "updated_at",
        }
    ),
    "omni_sla_events": frozenset(
        {
            "id",
            "tenant_id",
            "run_id",
            "node_id",
            "breached_at",
            "escalation_target",
            "created_at",
            "updated_at",
        }
    ),
}


def _apply_filters(stmt: Select, model: Type, filters: Sequence[QueryFilter]) -> Select:
    for f in filters:
        col = getattr(model, f.column)
        op = f.op
        val = f.value
        if op == "eq":
            stmt = stmt.where(col == val)
        elif op == "ne":
            stmt = stmt.where(col != val)
        elif op == "in" and isinstance(val, list):
            stmt = stmt.where(col.in_(val))
        elif op == "like" and isinstance(val, str):
            stmt = stmt.where(col.ilike(val))
        elif op == "gt":
            stmt = stmt.where(col > val)
        elif op == "lt":
            stmt = stmt.where(col < val)
        elif op == "gte":
            stmt = stmt.where(col >= val)
        elif op == "lte":
            stmt = stmt.where(col <= val)
    return stmt


async def _llm_structured(question: str) -> Optional[StructuredQuery]:
    system = (
        "You convert business questions into a StructuredQuery JSON for read-only analytics. "
        "Only use tables: omni_workflow_runs, human_interrupts, omni_workflow_definitions, omni_sla_events. "
        "These are OmniFlow internal tables only — not external CRM records (Twenty, Salesforce, etc.). "
        "For CRM companies/contacts/deals/pipeline questions, choose human_interrupts if the user asks about "
        "HITL/approvals, else omni_workflow_runs for run history — never invent external CRM tables. "
        "Use filters with op eq, ne, in, like, gt, lt, gte, lte. "
        "Example: failed runs → table omni_workflow_runs, filters status eq failed."
    )
    try:
        return await complete_with_tool_use(
            system=system,
            user_messages=[{"role": "user", "content": question[:8000]}],
            response_model=StructuredQuery,
            tool_name="emit_structured_query",
            tool_description="Emit validated structured query for allowlisted tables.",
        )
    except Exception as e:
        logger.warning("NL→structured LLM failed: %s", e)
        return None


def _heuristic_query(question: str) -> StructuredQuery:
    q = question.lower()
    if "interrupt" in q or "approval" in q or "pending" in q:
        fl = [QueryFilter(column="status", op="eq", value="pending")]
        if "fail" in q:
            fl = [QueryFilter(column="status", op="eq", value="rejected")]
        return StructuredQuery(
            table="human_interrupts",
            columns=["id", "status", "interrupt_step_id", "created_at"],
            filters=fl,
            limit=30,
            order_by="created_at",
            order_desc=True,
        )
    if "sla" in q or "breach" in q:
        return StructuredQuery(
            table="omni_sla_events",
            columns=["id", "run_id", "node_id", "breached_at", "escalation_target"],
            filters=[],
            limit=30,
            order_by="created_at",
            order_desc=True,
        )
    if "definition" in q or "workflow version" in q:
        return StructuredQuery(
            table="omni_workflow_definitions",
            columns=["id", "slug", "version", "is_active", "created_at"],
            filters=[],
            limit=30,
            order_by="created_at",
            order_desc=True,
        )
    return StructuredQuery(
        table="omni_workflow_runs",
        columns=["id", "definition_id", "status", "error_message", "created_at"],
        filters=[QueryFilter(column="status", op="eq", value="failed")]
        if "fail" in q
        else [],
        limit=50,
        order_by="created_at",
        order_desc=True,
    )


def _validate_sq(sq: StructuredQuery) -> StructuredQuery:
    allowed = ALLOWED_COLUMNS.get(sq.table)
    if not allowed:
        raise ValueError("invalid table")
    for c in sq.columns:
        if c not in allowed:
            raise ValueError(f"column not allowed: {c}")
    if sq.order_by and sq.order_by not in allowed:
        raise ValueError("order_by not allowed")
    for f in sq.filters:
        if f.column not in allowed:
            raise ValueError(f"filter column not allowed: {f.column}")
    return sq


async def run_structured_query(
    session: AsyncSession, tenant_id: str, sq: StructuredQuery
) -> List[Dict[str, Any]]:
    sq = _validate_sq(sq)
    model = TABLE_MODELS[sq.table]
    cols = [getattr(model, c) for c in sq.columns]
    stmt = select(*cols).where(model.tenant_id == tenant_id)
    stmt = _apply_filters(stmt, model, sq.filters)
    if sq.order_by:
        oc = getattr(model, sq.order_by)
        stmt = stmt.order_by(desc(oc) if sq.order_desc else asc(oc))
    lim = min(sq.limit, getattr(settings, "NL_SQL_MAX_ROWS", 500))
    stmt = stmt.limit(lim)
    res = await session.execute(stmt)
    out: List[Dict[str, Any]] = []
    for r in res.fetchall():
        out.append({sq.columns[i]: r[i] for i in range(len(sq.columns))})
    return out


async def execute_nl_query(
    session: AsyncSession,
    *,
    tenant_id: str,
    question: str,
) -> Dict[str, Any]:
    if _question_targets_external_crm(question):
        return {
            "source": "crm_router",
            "question": question,
            "structured_query": None,
            "row_count": 0,
            "rows": [],
            "notice": (
                "This NL query endpoint only searches OmniFlow internal tables "
                "(workflow runs, definitions, HITL interrupts, SLA events). "
                "For Twenty CRM or other external CRM data, use an agent run with "
                "crm:twenty:query (or your CRM adapter) or the GrowthFlow CRM tools — "
                "not copilot/nl-query."
            ),
        }

    sq = await _llm_structured(question)
    source = "llm"
    if sq is None:
        sq = _heuristic_query(question)
        source = "heuristic"
    try:
        sq = _validate_sq(sq)
    except Exception as e:
        sq = _heuristic_query(question)
        source = f"heuristic_after_error:{e}"
    rows = await run_structured_query(session, tenant_id, sq)
    return {
        "source": source,
        "question": question,
        "structured_query": sq.model_dump(),
        "row_count": len(rows),
        "rows": rows,
    }
