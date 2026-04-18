"""Caching decorators for functions and methods."""

import json
from functools import wraps
from typing import Any, Callable

from src.cache.client import delete_cache, get_cache, set_cache


def cache_result(ttl: int = 3600, key_prefix: str = ""):
    """
    Decorator to cache function results.

    Args:
        ttl: Time to live in seconds
        key_prefix: Prefix for cache key
    """

    def decorator(func: Callable) -> Callable:
        @wraps(func)
        async def async_wrapper(*args, **kwargs) -> Any:
            # Generate cache key from function name and arguments
            cache_key_parts = [key_prefix or func.__name__]
            cache_key_parts.extend(str(arg) for arg in args)
            cache_key_parts.extend(f"{k}={v}" for k, v in sorted(kwargs.items()))
            cache_key = ":".join(cache_key_parts)

            # Try to get from cache
            cached = await get_cache(cache_key)
            if cached:
                return json.loads(cached)

            # Call function and cache result
            result = await func(*args, **kwargs)
            await set_cache(cache_key, json.dumps(result), ttl)
            return result

        @wraps(func)
        def sync_wrapper(*args, **kwargs) -> Any:
            # For sync functions, just call directly
            return func(*args, **kwargs)

        # Return appropriate wrapper
        if hasattr(func, "__await__"):
            return async_wrapper
        return sync_wrapper

    return decorator


def invalidate_cache(*key_patterns):
    """
    Decorator to invalidate cache after function execution.

    Args:
        key_patterns: Cache key patterns to invalidate
    """

    def decorator(func: Callable) -> Callable:
        @wraps(func)
        async def async_wrapper(*args, **kwargs) -> Any:
            result = await func(*args, **kwargs)
            for pattern in key_patterns:
                await delete_cache(pattern)
            return result

        @wraps(func)
        def sync_wrapper(*args, **kwargs) -> Any:
            result = func(*args, **kwargs)
            for pattern in key_patterns:
                # Note: sync version won't actually work with async delete
                # This is a limitation - consider using Redis Lua scripts
                pass
            return result

        if hasattr(func, "__await__"):
            return async_wrapper
        return sync_wrapper

    return decorator
