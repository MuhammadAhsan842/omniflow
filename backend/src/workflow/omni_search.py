"""Cross-entity search across tenant-scoped Omni tables (v1 — SQL LIKE, not OpenSearch)."""

from __future__ import annotations

import re
from typing import Any, Dict, List

from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.workflow.omni_models import (
    OmniComment,
    OmniCommentThread,
    OmniEntityLink,
    OmniWorkflowDefinition,
    OmniWorkflowRun,
)


def _escape_like(s: str) -> str:
    return re.sub(r"([%_\\])", r"\\\1", s)


async def global_omni_search(
    session: AsyncSession,
    *,
    tenant_id: str,
    query: str,
    limit: int = 20,
) -> Dict[str, Any]:
    q = (query or "").strip()
    if len(q) < 2:
        return {
            "query": q,
            "results": [],
            "note": "Enter at least 2 characters.",
        }

    lim = min(max(limit, 1), 50)
    like = f"%{_escape_like(q)}%"
    results: List[Dict[str, Any]] = []

    # Workflow definitions (slug)
    stmt_def = (
        select(OmniWorkflowDefinition)
        .where(
            OmniWorkflowDefinition.tenant_id == tenant_id,
            OmniWorkflowDefinition.slug.ilike(like),
        )
        .order_by(OmniWorkflowDefinition.updated_at.desc())
        .limit(lim)
    )
    for row in (await session.execute(stmt_def)).scalars().all():
        results.append(
            {
                "type": "workflow_definition",
                "id": row.id,
                "title": row.slug,
                "snippet": f"v{row.version} active={row.is_active}",
                "ref": {"slug": row.slug, "version": row.version},
            }
        )

    # Runs: match UUID prefix / contains
    if len(results) < lim:
        stmt_run = (
            select(OmniWorkflowRun)
            .where(
                OmniWorkflowRun.tenant_id == tenant_id,
                or_(
                    OmniWorkflowRun.id.ilike(like),
                    OmniWorkflowRun.status.ilike(like),
                ),
            )
            .order_by(OmniWorkflowRun.updated_at.desc())
            .limit(lim - len(results))
        )
        for row in (await session.execute(stmt_run)).scalars().all():
            results.append(
                {
                    "type": "workflow_run",
                    "id": row.id,
                    "title": row.status,
                    "snippet": (row.error_message or "")[:200],
                    "ref": {"definition_id": row.definition_id},
                }
            )

    # Comments (body)
    if len(results) < lim:
        stmt_c = (
            select(OmniComment, OmniCommentThread)
            .join(OmniCommentThread, OmniComment.thread_id == OmniCommentThread.id)
            .where(
                OmniCommentThread.tenant_id == tenant_id,
                OmniComment.body.ilike(like),
            )
            .order_by(OmniComment.created_at.desc())
            .limit(lim - len(results))
        )
        for c, th in (await session.execute(stmt_c)).all():
            results.append(
                {
                    "type": "comment",
                    "id": c.id,
                    "title": th.context_type,
                    "snippet": c.body[:240],
                    "ref": {"context_type": th.context_type, "context_id": th.context_id},
                }
            )

    # Entity links
    if len(results) < lim:
        stmt_el = (
            select(OmniEntityLink)
            .where(
                OmniEntityLink.tenant_id == tenant_id,
                or_(
                    OmniEntityLink.canonical_id.ilike(like),
                    OmniEntityLink.external_id.ilike(like),
                    OmniEntityLink.system.ilike(like),
                ),
            )
            .order_by(OmniEntityLink.updated_at.desc())
            .limit(lim - len(results))
        )
        for row in (await session.execute(stmt_el)).scalars().all():
            results.append(
                {
                    "type": "entity_link",
                    "id": row.id,
                    "title": f"{row.system}:{row.external_type}",
                    "snippet": f"{row.canonical_type} {row.canonical_id} → {row.external_id}"[:240],
                    "ref": {},
                }
            )

    return {
        "query": q,
        "results": results[:lim],
        "note": "SQL ilike across definitions, runs, comments, entity links; add OpenSearch/pg_trgm for scale.",
    }
