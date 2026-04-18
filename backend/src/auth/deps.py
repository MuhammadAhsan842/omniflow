"""Dependency and auth guards."""
from typing import Any, Dict, Optional

from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.config import settings
from src.debug_agent_ndjson import agent_debug_log
from src.db.session import get_db
from src.auth.jwt import decode_token
from src.auth.rbac import has_permission
from src.auth.models import User

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/login")
oauth2_scheme_optional = OAuth2PasswordBearer(
    tokenUrl="/api/v1/auth/login",
    auto_error=False,
)


async def get_current_user(token: str = Depends(oauth2_scheme)) -> dict:
    payload = decode_token(token)
    user_id: str = payload.get("user_id")
    tenant_id: str = payload.get("tenant_id")
    if not user_id or not tenant_id:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid user data")
    return {"user_id": user_id, "tenant_id": tenant_id}


async def permission_required(permission: str, current_user: dict = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    allowed = await has_permission(current_user["user_id"], current_user["tenant_id"], permission, db)
    if not allowed:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Forbidden: insufficient permissions")
    return True


def require_permission(permission: str):
    async def _dependency(current_user: dict = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
        allowed = await has_permission(current_user["user_id"], current_user["tenant_id"], permission, db)
        if not allowed:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Forbidden: insufficient permissions")
        return True

    return _dependency


def require_permission_user(permission: str):
    """Like require_permission but returns the authenticated user dict (user_id, tenant_id)."""

    async def _dependency(current_user: dict = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
        allowed = await has_permission(current_user["user_id"], current_user["tenant_id"], permission, db)
        if not allowed:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Forbidden: insufficient permissions")
        return current_user

    return _dependency


def require_user(permission: str):
    """Enforce permission and return the persisted User row (routes must not use `User = Depends(require_permission(...))`)."""

    async def _dependency(current_user: dict = Depends(get_current_user), db: AsyncSession = Depends(get_db)) -> User:
        allowed = await has_permission(
            current_user["user_id"], current_user["tenant_id"], permission, db
        )
        if not allowed:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Forbidden: insufficient permissions",
            )
        user = await db.get(User, current_user["user_id"])
        if user is None:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED, detail="User not found"
            )
        return user

    return _dependency


async def _optional_current_user(
    token: Optional[str] = Depends(oauth2_scheme_optional),
) -> Optional[Dict[str, Any]]:
    if not token:
        return None
    try:
        payload = decode_token(token)
        uid, tid = payload.get("user_id"), payload.get("tenant_id")
        if not uid or not tid:
            return None
        return {
            "user_id": str(uid),
            "tenant_id": str(tid),
            "is_superuser": bool(payload.get("is_superuser")),
        }
    except Exception:
        return None


def require_omni_user(permission: str):
    """
    JWT + RBAC for Omni platform routes.
    When ``AGENTS_AUTH_DISABLED`` is True and there is no valid bearer token, resolves a tenant
    User the same way the Agents API dev bypass does (dev parity with ``/agents/run``).
    """

    async def _dependency(
        optional_user: Optional[Dict[str, Any]] = Depends(_optional_current_user),
        db: AsyncSession = Depends(get_db),
    ) -> User:
        if optional_user:
            agent_debug_log(
                "H2",
                "deps.require_omni_user",
                "jwt_path",
                {"permission": permission},
            )
            user = await db.get(User, str(optional_user["user_id"]))
            if user is None:
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="User not found",
                )
            # Super Admin in DB must pass even when JWT `is_superuser` lags (e.g. old token) or is unset.
            jwt_super = bool(optional_user.get("is_superuser"))
            db_super = bool(getattr(user, "is_superuser", False))
            if jwt_super or db_super:
                return user
            allowed = await has_permission(
                str(optional_user["user_id"]),
                str(optional_user["tenant_id"]),
                permission,
                db,
            )
            if not allowed:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Forbidden: insufficient permissions",
                )
            return user
        if settings.AGENTS_AUTH_DISABLED:
            agent_debug_log(
                "H2",
                "deps.require_omni_user",
                "agents_auth_disabled_fallback",
                {"permission": permission},
            )
            user = await db.get(User, settings.AGENTS_DEV_USER_ID)
            branch = "dev_user_id"
            if user is None:
                res = await db.execute(
                    select(User).where(User.tenant_id == settings.AGENTS_DEV_TENANT_ID).limit(1)
                )
                user = res.scalar_one_or_none()
                branch = "tenant_first"
            if user is None:
                res = await db.execute(select(User).limit(1))
                user = res.scalar_one_or_none()
                branch = "any_first"
            if user is not None:
                agent_debug_log(
                    "H2",
                    "deps.require_omni_user",
                    "dev_user_resolved",
                    {"branch": branch},
                )
                return user
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Not authenticated",
        )

    return _dependency
