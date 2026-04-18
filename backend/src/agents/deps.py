"""Agent API dependencies: optional RBAC bypass for local testing and OSS agent runs."""

from __future__ import annotations

from typing import Callable

from fastapi import Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from src.auth.deps import oauth2_scheme_optional
from src.auth.jwt import decode_token
from src.auth.rbac import has_permission
from src.config import settings
from src.db.session import get_db


def _dev_actor() -> dict[str, str]:
    return {
        "user_id": settings.AGENTS_DEV_USER_ID,
        "tenant_id": settings.AGENTS_DEV_TENANT_ID,
    }


async def _user_from_token(token: str | None) -> dict[str, str]:
    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Not authenticated",
        )
    payload = decode_token(token)
    user_id: str | None = payload.get("user_id")
    tenant_id: str | None = payload.get("tenant_id")
    if not user_id or not tenant_id:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid user data",
        )
    return {"user_id": user_id, "tenant_id": tenant_id}


def require_agents_permission(permission: str) -> Callable[..., object]:
    """
    JWT + RBAC when AGENTS_AUTH_DISABLED is False.
    When AGENTS_AUTH_DISABLED is True (default for dev), returns a fixed tenant/user without JWT.
    """

    async def _dependency(
        db: AsyncSession = Depends(get_db),
        token: str | None = Depends(oauth2_scheme_optional),
    ) -> dict[str, str]:
        if settings.AGENTS_AUTH_DISABLED:
            return _dev_actor()
        user = await _user_from_token(token)
        allowed = await has_permission(
            user["user_id"], user["tenant_id"], permission, db
        )
        if not allowed:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Forbidden: insufficient permissions",
            )
        return user

    return _dependency
