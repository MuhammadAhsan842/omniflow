"""RBAC permission checking."""
from typing import List

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.auth.models import Permission, Role, User, UserRole
from src.debug_agent_ndjson import agent_debug_log


def match_permission(store_permission: str, requested_permission: str) -> bool:
    s = (store_permission or "").strip()
    r = (requested_permission or "").strip()
    if s == "*:*:*":
        return True
    if s == r:
        return True

    stored = s.split(":")
    requested = r.split(":")
    if len(stored) != len(requested):
        return False

    for sp, rp in zip(stored, requested):
        if sp == "*":
            continue
        if sp != rp:
            return False
    return True


async def get_user_permissions(user_id: str, tenant_id: str, db: AsyncSession) -> List[str]:
    stmt = (
        select(Permission.permission_string)
        .join(Role, Role.id == Permission.role_id)
        .join(UserRole, UserRole.role_id == Role.id)
        .where(UserRole.user_id == user_id, UserRole.tenant_id == tenant_id)
    )

    result = await db.execute(stmt)
    return [row[0] for row in result.all()]


async def has_permission(user_id: str, tenant_id: str, requested_permission: str, db: AsyncSession) -> bool:
    user = await db.get(User, user_id)
    if user is not None and user.tenant_id == tenant_id and getattr(user, "is_superuser", False):
        return True
    permissions = await get_user_permissions(user_id, tenant_id, db)
    for p in permissions:
        if match_permission(p, requested_permission):
            if requested_permission == "workflow:trigger:create":
                agent_debug_log(
                    "H3",
                    "rbac.has_permission",
                    "workflow_direct_match",
                    {"matched_pattern": p[:48] if p else ""},
                )
            return True
    # Anyone who may run the agent graph may draft / trigger Omni workflows (Copilot + platform).
    if requested_permission == "workflow:trigger:create":
        for p in permissions:
            if match_permission(p, "agents:graph:run"):
                agent_debug_log("H3", "rbac.has_permission", "workflow_via_agents_graph_run", {})
                return True
        agent_debug_log(
            "H3",
            "rbac.has_permission",
            "workflow_denied",
            {"perm_count": len(permissions)},
        )
    return False
