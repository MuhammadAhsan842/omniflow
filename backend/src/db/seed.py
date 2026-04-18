"""Database seeding script for system roles and permissions."""

import asyncio
from sqlalchemy import select
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession
from sqlalchemy.orm import sessionmaker

from src.config import settings
from src.auth.models import Role, Permission, User
from src.db.base import Base


# Define all system roles with their permissions
SYSTEM_ROLES = {
    "Super Admin": {
        "description": "Full access to all modules and administrative functions",
        "permissions": [
            "*:*:*",  # Wildcard for all permissions
        ],
    },
    "Ops Manager": {
        "description": "Manage operations across all modules",
        "permissions": [
            "talent:*:*",
            "finance:*:*",
            "sales:*:*",
            "marketing:*:*",
            "workflow:*:*",
            "dashboard:kpis:view",
            "dashboard:activity:view",
        ],
    },
    "HR Director": {
        "description": "Full access to talent management",
        "permissions": [
            "talent:jobs:create",
            "talent:jobs:read",
            "talent:jobs:update",
            "talent:jobs:delete",
            "talent:candidates:create",
            "talent:candidates:read",
            "talent:candidates:update",
            "talent:candidates:screen",
            "talent:employees:read",
            "talent:employees:update",
            "dashboard:kpis:view",
        ],
    },
    "Finance Manager": {
        "description": "Full access to finance management",
        "permissions": [
            "finance:invoices:create",
            "finance:invoices:read",
            "finance:invoices:update",
            "finance:invoices:pay",
            "finance:payments:create",
            "finance:payments:read",
            "finance:payments:approve",
            "finance:reports:view",
            "dashboard:kpis:view",
        ],
    },
    "Sales Lead": {
        "description": "Manage sales opportunities and deals",
        "permissions": [
            "sales:opportunities:create",
            "sales:opportunities:read",
            "sales:opportunities:update",
            "sales:opportunities:close",
            "sales:deals:view",
            "sales:pipeline:view",
            "dashboard:kpis:view",
        ],
    },
    "Marketing Head": {
        "description": "Manage marketing campaigns and analytics",
        "permissions": [
            "marketing:campaigns:create",
            "marketing:campaigns:read",
            "marketing:campaigns:update",
            "marketing:campaigns:launch",
            "marketing:analytics:view",
            "marketing:audiences:manage",
            "dashboard:kpis:view",
            "workflow:trigger:create",
        ],
    },
    "Viewer": {
        "description": "Read-only access to dashboards and reports",
        "permissions": [
            "dashboard:kpis:view",
            "dashboard:activity:view",
            "talent:jobs:read",
            "talent:candidates:read",
            "finance:reports:view",
            "sales:pipeline:view",
            "marketing:analytics:view",
        ],
    },
}


async def seed_roles(session: AsyncSession, tenant_id: str):
    """Seed system roles and permissions."""
    for role_name, role_config in SYSTEM_ROLES.items():
        # Check if role already exists
        stmt = select(Role).where(
            (Role.tenant_id == tenant_id) & (Role.name == role_name)
        )
        existing = await session.execute(stmt)
        if existing.scalar_one_or_none():
            print(f"Role '{role_name}' already exists for tenant {tenant_id}")
            continue

        # Create role
        role = Role(
            tenant_id=tenant_id,
            name=role_name,
            description=role_config["description"],
            is_system=True,
        )
        session.add(role)
        await session.flush()

        # Add permissions
        for permission_string in role_config["permissions"]:
            permission = Permission(
                role_id=role.id,
                permission_string=permission_string,
                conditions=None,
            )
            session.add(permission)

        print(f"Created role '{role_name}' with {len(role_config['permissions'])} permissions")

    await session.commit()


async def main():
    """Main seeding function."""
    # Create async engine
    engine = create_async_engine(settings.DATABASE_URL, echo=False)

    # Create tables if they don't exist
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    # Create session
    async_session = sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)

    async with async_session() as session:
        # Get or create default tenant
        # For now, we'll use a fixed default tenant ID
        default_tenant_id = "default"

        print(f"Seeding roles for tenant: {default_tenant_id}")
        await seed_roles(session, default_tenant_id)
        print("Seeding completed successfully!")

    await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
