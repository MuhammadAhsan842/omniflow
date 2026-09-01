"""Access Control business logic — roles, permissions, assignments.

The RBAC tables (roles / permissions / user_roles) shipped long ago but had
no management API. This service is the missing CRUD layer that powers the
Access Control page.
"""

import logging
import uuid as uuid_module
from typing import Optional

from sqlalchemy import select, func, delete
from sqlalchemy.orm import selectinload
from sqlalchemy.ext.asyncio import AsyncSession

from src.auth.models import Role, Permission, UserRole, User

logger = logging.getLogger(__name__)


# Canonical permission strings the product actually gates on, grouped for the
# Access Control matrix. `*:*:*` (super admin) is intentionally not listed —
# it is granted by the is_superuser flag, not by role assignment.
PERMISSION_CATALOG = [
    {"module": "Dashboard", "permissions": ["dashboard:kpis:view", "dashboard:activity:view"]},
    {
        "module": "TalentFlow",
        "permissions": [
            "talent:jobs:view", "talent:jobs:create",
            "talent:candidates:view", "talent:candidates:create", "talent:candidates:screen",
        ],
    },
    {
        "module": "FinanceFlow",
        "permissions": [
            "finance:invoices:view", "finance:invoices:create", "finance:invoices:pay",
            "finance:payments:view", "finance:payments:create", "finance:payments:approve",
        ],
    },
    {
        "module": "GrowthFlow",
        "permissions": [
            "sales:opportunities:view", "sales:opportunities:manage", "sales:pipeline:view",
        ],
    },
    {
        "module": "MarketFlow",
        "permissions": [
            "marketing:campaigns:view", "marketing:campaigns:manage", "marketing:analytics:view",
        ],
    },
    {"module": "Workflows", "permissions": ["workflow:trigger:create", "workflow:definitions:manage"]},
    {"module": "AI Agents", "permissions": ["agents:graph:run", "agents:interrupts:resolve"]},
    {"module": "Integrations", "permissions": ["integrations:catalog:view", "integrations:sync:manage"]},
    {"module": "Access Control", "permissions": ["rbac:roles:view", "rbac:roles:manage"]},
]

_ALL_PERMISSIONS = {p for grp in PERMISSION_CATALOG for p in grp["permissions"]}


class RoleNotFound(Exception):
    """Raised when a role id does not exist in the tenant."""


class SystemRoleProtected(Exception):
    """Raised when a write would mutate a built-in system role."""


def _role_dict(role: Role, member_count: int) -> dict:
    return {
        "id": role.id,
        "name": role.name,
        "description": role.description,
        "is_system": bool(role.is_system),
        "permissions": sorted(p.permission_string for p in role.permissions),
        "member_count": member_count,
        "created_at": role.created_at.isoformat() if role.created_at else None,
    }


class RbacService:
    """Role and permission management."""

    @staticmethod
    async def list_roles(tenant_id: str, db: AsyncSession) -> list[dict]:
        stmt = (
            select(Role)
            .where(Role.tenant_id == tenant_id)
            .options(selectinload(Role.permissions))
            .order_by(Role.is_system.desc(), Role.name)
        )
        roles = list((await db.execute(stmt)).scalars().all())
        count_stmt = (
            select(UserRole.role_id, func.count(UserRole.id))
            .where(UserRole.tenant_id == tenant_id)
            .group_by(UserRole.role_id)
        )
        counts = {rid: int(c) for rid, c in (await db.execute(count_stmt)).all()}
        return [_role_dict(r, counts.get(r.id, 0)) for r in roles]

    @staticmethod
    async def get_role(role_id: str, tenant_id: str, db: AsyncSession) -> dict:
        role = await RbacService._load(role_id, tenant_id, db)
        count = await db.scalar(
            select(func.count(UserRole.id)).where(UserRole.role_id == role_id)
        )
        return _role_dict(role, int(count or 0))

    @staticmethod
    async def _load(role_id: str, tenant_id: str, db: AsyncSession) -> Role:
        stmt = (
            select(Role)
            .where(Role.id == role_id, Role.tenant_id == tenant_id)
            .options(selectinload(Role.permissions))
        )
        role = (await db.execute(stmt)).scalar_one_or_none()
        if role is None:
            raise RoleNotFound(role_id)
        return role

    @staticmethod
    async def create_role(
        tenant_id: str,
        name: str,
        description: Optional[str],
        permissions: list[str],
        db: AsyncSession,
    ) -> dict:
        role = Role(
            id=str(uuid_module.uuid4()),
            tenant_id=tenant_id,
            name=name.strip(),
            description=(description or "").strip() or None,
            is_system=False,
        )
        db.add(role)
        await db.flush()
        for perm in _dedupe(permissions):
            db.add(Permission(
                id=str(uuid_module.uuid4()), role_id=role.id, permission_string=perm
            ))
        await db.flush()
        role = await RbacService._load(role.id, tenant_id, db)
        return _role_dict(role, 0)

    @staticmethod
    async def update_role(
        role_id: str,
        tenant_id: str,
        name: Optional[str],
        description: Optional[str],
        db: AsyncSession,
    ) -> dict:
        role = await RbacService._load(role_id, tenant_id, db)
        if name is not None:
            role.name = name.strip()
        if description is not None:
            role.description = description.strip() or None
        await db.flush()
        return await RbacService.get_role(role_id, tenant_id, db)

    @staticmethod
    async def set_permissions(
        role_id: str, tenant_id: str, permissions: list[str], db: AsyncSession
    ) -> dict:
        role = await RbacService._load(role_id, tenant_id, db)
        if role.is_system:
            raise SystemRoleProtected(role_id)
        await db.execute(delete(Permission).where(Permission.role_id == role_id))
        for perm in _dedupe(permissions):
            db.add(Permission(
                id=str(uuid_module.uuid4()), role_id=role_id, permission_string=perm
            ))
        await db.flush()
        return await RbacService.get_role(role_id, tenant_id, db)

    @staticmethod
    async def delete_role(role_id: str, tenant_id: str, db: AsyncSession) -> None:
        role = await RbacService._load(role_id, tenant_id, db)
        if role.is_system:
            raise SystemRoleProtected(role_id)
        await db.execute(delete(UserRole).where(UserRole.role_id == role_id))
        await db.delete(role)
        await db.flush()

    @staticmethod
    async def list_users_with_roles(tenant_id: str, db: AsyncSession) -> list[dict]:
        users = list(
            (await db.execute(select(User).where(User.tenant_id == tenant_id))).scalars().all()
        )
        ur_stmt = (
            select(UserRole.user_id, Role.name)
            .join(Role, Role.id == UserRole.role_id)
            .where(UserRole.tenant_id == tenant_id)
        )
        roles_by_user: dict[str, list[str]] = {}
        for uid, rname in (await db.execute(ur_stmt)).all():
            roles_by_user.setdefault(uid, []).append(rname)
        return [
            {
                "id": u.id,
                "email": u.email,
                "is_superuser": bool(u.is_superuser),
                "is_active": bool(u.is_active),
                "roles": sorted(roles_by_user.get(u.id, [])),
            }
            for u in users
        ]

    @staticmethod
    async def assign_role(
        user_id: str, role_id: str, tenant_id: str, assigned_by: str, db: AsyncSession
    ) -> dict:
        await RbacService._load(role_id, tenant_id, db)  # validates role exists in tenant
        existing = await db.execute(
            select(UserRole).where(
                UserRole.user_id == user_id,
                UserRole.role_id == role_id,
                UserRole.tenant_id == tenant_id,
            )
        )
        if existing.scalar_one_or_none() is None:
            db.add(UserRole(
                id=str(uuid_module.uuid4()), user_id=user_id, role_id=role_id,
                tenant_id=tenant_id, assigned_by=assigned_by,
            ))
            await db.flush()
        return {"user_id": user_id, "role_id": role_id, "assigned": True}


def _dedupe(permissions: list[str]) -> list[str]:
    """Keep only known, non-empty permission strings, de-duplicated."""
    seen: set[str] = set()
    out: list[str] = []
    for p in permissions or []:
        p = (p or "").strip()
        if p and p in _ALL_PERMISSIONS and p not in seen:
            seen.add(p)
            out.append(p)
    return out
