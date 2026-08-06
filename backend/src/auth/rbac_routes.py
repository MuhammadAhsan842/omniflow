"""Access Control routes — role & permission management.

Powers the Access Control page. Reads require `rbac:roles:view`; writes
require `rbac:roles:manage`. Super admins bypass both (rbac.has_permission).
"""

import logging
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from src.auth.deps import require_user
from src.auth.models import User
from src.auth.rbac_service import (
    PERMISSION_CATALOG,
    RbacService,
    RoleNotFound,
    SystemRoleProtected,
)
from src.db.session import get_db

logger = logging.getLogger(__name__)
router = APIRouter()


class RoleCreateRequest(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    description: Optional[str] = None
    permissions: list[str] = []


class RoleUpdateRequest(BaseModel):
    name: Optional[str] = Field(default=None, max_length=100)
    description: Optional[str] = None


class PermissionsRequest(BaseModel):
    permissions: list[str] = []


class AssignRoleRequest(BaseModel):
    user_id: str
    role_id: str


@router.get("/permission-catalog")
async def permission_catalog(
    current_user: User = Depends(require_user("rbac:roles:view")),
):
    """The canonical permission strings, grouped by module — the matrix columns."""
    return {"catalog": PERMISSION_CATALOG}


@router.get("/roles")
async def list_roles(
    current_user: User = Depends(require_user("rbac:roles:view")),
    db: AsyncSession = Depends(get_db),
):
    """List every role in the tenant with its permissions and member count."""
    return await RbacService.list_roles(current_user.tenant_id, db)


@router.post("/roles")
async def create_role(
    request: RoleCreateRequest,
    current_user: User = Depends(require_user("rbac:roles:manage")),
    db: AsyncSession = Depends(get_db),
):
    """Create a new (non-system) role."""
    role = await RbacService.create_role(
        current_user.tenant_id, request.name, request.description, request.permissions, db
    )
    await db.commit()
    return role


@router.get("/roles/{role_id}")
async def get_role(
    role_id: str,
    current_user: User = Depends(require_user("rbac:roles:view")),
    db: AsyncSession = Depends(get_db),
):
    """Fetch a single role."""
    try:
        return await RbacService.get_role(role_id, current_user.tenant_id, db)
    except RoleNotFound:
        raise HTTPException(status_code=404, detail="Role not found")


@router.patch("/roles/{role_id}")
async def update_role(
    role_id: str,
    request: RoleUpdateRequest,
    current_user: User = Depends(require_user("rbac:roles:manage")),
    db: AsyncSession = Depends(get_db),
):
    """Rename a role or edit its description."""
    try:
        role = await RbacService.update_role(
            role_id, current_user.tenant_id, request.name, request.description, db
        )
    except RoleNotFound:
        raise HTTPException(status_code=404, detail="Role not found")
    await db.commit()
    return role


@router.put("/roles/{role_id}/permissions")
async def set_role_permissions(
    role_id: str,
    request: PermissionsRequest,
    current_user: User = Depends(require_user("rbac:roles:manage")),
    db: AsyncSession = Depends(get_db),
):
    """Replace the full permission set of a role."""
    try:
        role = await RbacService.set_permissions(
            role_id, current_user.tenant_id, request.permissions, db
        )
    except RoleNotFound:
        raise HTTPException(status_code=404, detail="Role not found")
    except SystemRoleProtected:
        raise HTTPException(status_code=403, detail="System roles cannot be edited")
    await db.commit()
    return role


@router.delete("/roles/{role_id}")
async def delete_role(
    role_id: str,
    current_user: User = Depends(require_user("rbac:roles:manage")),
    db: AsyncSession = Depends(get_db),
):
    """Delete a non-system role (and its assignments)."""
    try:
        await RbacService.delete_role(role_id, current_user.tenant_id, db)
    except RoleNotFound:
        raise HTTPException(status_code=404, detail="Role not found")
    except SystemRoleProtected:
        raise HTTPException(status_code=403, detail="System roles cannot be deleted")
    await db.commit()
    return {"id": role_id, "deleted": True}


@router.get("/users")
async def list_users(
    current_user: User = Depends(require_user("rbac:roles:view")),
    db: AsyncSession = Depends(get_db),
):
    """List tenant users with the roles assigned to each."""
    return await RbacService.list_users_with_roles(current_user.tenant_id, db)


@router.post("/assignments")
async def assign_role(
    request: AssignRoleRequest,
    current_user: User = Depends(require_user("rbac:roles:manage")),
    db: AsyncSession = Depends(get_db),
):
    """Assign a role to a user."""
    try:
        result = await RbacService.assign_role(
            request.user_id, request.role_id, current_user.tenant_id, str(current_user.id), db
        )
    except RoleNotFound:
        raise HTTPException(status_code=404, detail="Role not found")
    await db.commit()
    return result
