"""Authentication service and user management."""
import uuid
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from src.auth.models import User, Role, UserRole
from src.auth.jwt import create_access_token, create_refresh_token


async def get_user_by_email(email: str, db: AsyncSession) -> User | None:
    result = await db.execute(select(User).where(User.email == email))
    return result.scalar_one_or_none()


async def create_user(email: str, password: str, tenant_id: str, db: AsyncSession) -> User:
    user = User(id=str(uuid.uuid4()), email=email, tenant_id=tenant_id)
    user.set_password(password)
    db.add(user)
    await db.commit()
    await db.refresh(user)
    return user


async def authenticate_user(email: str, password: str, db: AsyncSession) -> User | None:
    user = await get_user_by_email(email, db)
    if not user or not user.is_active:
        return None
    if not user.verify_password(password):
        return None
    return user


def create_tokens_for_user(user: User) -> dict:
    data = {
        "user_id": user.id,
        "tenant_id": user.tenant_id,
        "email": user.email,
        "is_superuser": user.is_superuser,
    }
    access_token = create_access_token(data=data)
    refresh_token = create_refresh_token(data=data)
    return {
        "access_token": access_token,
        "refresh_token": refresh_token,
        "token_type": "bearer"
    }


async def assign_role_to_user(user_id: str, role_id: str, tenant_id: str, assigned_by: str, db: AsyncSession) -> UserRole:
    user_role = UserRole(
        id=str(uuid.uuid4()),
        user_id=user_id,
        role_id=role_id,
        tenant_id=tenant_id,
        assigned_by=assigned_by
    )
    db.add(user_role)
    await db.commit()
    await db.refresh(user_role)
    return user_role
