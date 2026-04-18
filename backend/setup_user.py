import asyncio
import uuid
from src.db.session import async_session
from src.auth.models import User

async def create_admin_user():
    async with async_session() as session:
        user = User(
            id=str(uuid.uuid4()),
            tenant_id="default",
            email="admin@omniflow.dev",
            is_active=True,
            is_superuser=True
        )
        user.set_password("password123")
        session.add(user)
        try:
            await session.commit()
            print("Admin user created successfully")
        except Exception as e:
            print(f"User already exists or error: {e}")

if __name__ == "__main__":
    asyncio.run(create_admin_user())
