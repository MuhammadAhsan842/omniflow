"""Authentication Routes"""

import asyncio
import logging

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, status
from pydantic import BaseModel, EmailStr
from sqlalchemy.ext.asyncio import AsyncSession

from src.db.session import get_db
from src.auth.service import authenticate_user, create_tokens_for_user, create_user, get_user_by_email
from src.auth.deps import get_current_user
from src.auth.jwt import decode_token
from src.auth.models import User
from src.events.producer import publish_event, EventType

logger = logging.getLogger(__name__)

# Kafka publish must not block login/register: unreachable brokers can stall for tens of seconds.
_AUDIT_PUBLISH_TIMEOUT_S = 3.0

router = APIRouter()


async def _publish_login_audit_async(user_id: str, tenant_id: str, email: str) -> None:
    try:
        await asyncio.wait_for(
            publish_event(
                event_type=EventType.AUDIT_USER_LOGIN,
                tenant_id=tenant_id,
                user_id=user_id,
                data={
                    "email": email,
                    "ip_address": "0.0.0.0",
                    "user_agent": "unknown",
                },
            ),
            timeout=_AUDIT_PUBLISH_TIMEOUT_S,
        )
    except asyncio.TimeoutError:
        logger.warning("AUDIT_USER_LOGIN publish timed out after %ss", _AUDIT_PUBLISH_TIMEOUT_S)
    except Exception as e:
        logger.warning("AUDIT_USER_LOGIN publish skipped: %s", e)


async def _publish_user_created_audit_async(user_id: str, tenant_id: str, email: str) -> None:
    try:
        await asyncio.wait_for(
            publish_event(
                event_type=EventType.AUDIT_USER_CREATED,
                tenant_id=tenant_id,
                user_id=user_id,
                data={"email": email},
            ),
            timeout=_AUDIT_PUBLISH_TIMEOUT_S,
        )
    except asyncio.TimeoutError:
        logger.warning("AUDIT_USER_CREATED publish timed out after %ss", _AUDIT_PUBLISH_TIMEOUT_S)
    except Exception as e:
        logger.warning("AUDIT_USER_CREATED publish skipped: %s", e)


class LoginRequest(BaseModel):
    """Login request"""
    email: EmailStr
    password: str


class UserPublic(BaseModel):
    """Safe user payload for clients (matches frontend `User` subset)."""

    id: str
    email: str
    tenant_id: str
    name: str
    role: str = "viewer"
    permissions: list[str] = []
    created_at: str = ""


class LoginResponse(BaseModel):
    """Login / refresh response (tokens + user for UI stores)."""

    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    user: UserPublic


def _user_public(u: User) -> UserPublic:
    name = u.email.split("@", 1)[0] if u.email else "User"
    created_at = ""
    ca = getattr(u, "created_at", None)
    if ca is not None:
        created_at = ca.isoformat() if hasattr(ca, "isoformat") else str(ca)
    if u.is_superuser:
        return UserPublic(
            id=u.id,
            email=u.email,
            tenant_id=u.tenant_id,
            name=name,
            role="super_admin",
            permissions=["*:*:*"],
            created_at=created_at,
        )
    return UserPublic(
        id=u.id,
        email=u.email,
        tenant_id=u.tenant_id,
        name=name,
        role="viewer",
        permissions=[],
        created_at=created_at,
    )


class RegisterRequest(BaseModel):
    email: EmailStr
    password: str
    tenant_id: str


class RefreshRequest(BaseModel):
    refresh_token: str


@router.post("/login", response_model=LoginResponse)
async def login(
    request: LoginRequest,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
):
    """
    User login endpoint
    
    Returns access and refresh tokens
    """
    user = await authenticate_user(request.email, request.password, db)
    if not user:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid credentials")

    # Never await Kafka on the hot path — local/dev often has no broker; aiokafka can stall for a long time.
    background_tasks.add_task(
        _publish_login_audit_async,
        str(user.id),
        user.tenant_id,
        user.email,
    )

    tokens = create_tokens_for_user(user)
    return LoginResponse(**tokens, user=_user_public(user))


@router.post("/register", status_code=status.HTTP_201_CREATED)
async def register(
    request: RegisterRequest,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
):
    existing = await get_user_by_email(request.email, db)
    if existing:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Email already in use")
    user = await create_user(request.email, request.password, request.tenant_id, db)

    background_tasks.add_task(
        _publish_user_created_audit_async,
        str(user.id),
        user.tenant_id,
        user.email,
    )

    return {"user_id": user.id, "email": user.email, "tenant_id": user.tenant_id}


@router.post("/refresh", response_model=LoginResponse)
async def refresh_token(request: RefreshRequest):
    payload = decode_token(request.refresh_token)
    user_id = payload.get("user_id")
    tenant_id = payload.get("tenant_id")
    email = payload.get("email")
    if not user_id or not tenant_id or not email:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid refresh token")
    is_superuser = bool(payload.get("is_superuser"))
    u = User(
        id=str(user_id),
        tenant_id=str(tenant_id),
        email=str(email),
        hashed_password="",
        is_superuser=is_superuser,
    )
    tokens = create_tokens_for_user(u)
    return LoginResponse(**tokens, user=_user_public(u))


@router.post("/logout")
async def logout():
    """User logout endpoint"""
    return {"message": "Logged out successfully"}


@router.get("/me")
async def me():
    """Get current user profile"""
    return {"user_id": "placeholder", "email": "user@example.com"}
