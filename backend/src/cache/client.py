"""Redis client and caching utilities."""

import aioredis
from src.config import settings


class RedisClient:
    """Redis connection pool manager."""

    _instance = None

    @classmethod
    async def get_instance(cls):
        if cls._instance is None:
            cls._instance = await aioredis.create_redis_pool(settings.REDIS_URL)
        return cls._instance

    @classmethod
    async def close(cls):
        if cls._instance:
            cls._instance.close()
            await cls._instance.wait_closed()
            cls._instance = None


async def get_redis():
    """Dependency for getting Redis connection."""
    return await RedisClient.get_instance()


def cache_key(*parts):
    """Generate cache key from parts."""
    return ":".join(str(p) for p in parts)


async def set_cache(key: str, value: str, ttl: int = 3600):
    """Set value in cache with TTL."""
    redis = await RedisClient.get_instance()
    await redis.setex(key, ttl, value)


async def get_cache(key: str) -> str | None:
    """Get value from cache."""
    redis = await RedisClient.get_instance()
    return await redis.get(key, encoding="utf-8")


async def delete_cache(key: str):
    """Delete key from cache."""
    redis = await RedisClient.get_instance()
    await redis.delete(key)
