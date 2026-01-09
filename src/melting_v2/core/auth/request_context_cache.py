"""
Simple In-Memory Request Context Cache

This module provides a lightweight in-memory cache for RequestContext data
to avoid repeated database lookups on every request. The cache uses a 10-minute
TTL with sliding window expiration (refreshes on access).
"""

import threading
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, Optional

from melting_v2.core.infrastructure.logging import app_logger


class RequestContextCache:
    """Thread-safe in-memory cache for request context data"""

    def __init__(self, ttl_minutes: int = 10):
        """
        Initialize the cache with a configurable TTL

        Args:
            ttl_minutes: Time-to-live in minutes (default 10)
        """
        self._cache: Dict[str, tuple[Dict[str, Any], datetime]] = {}
        self._ttl = timedelta(minutes=ttl_minutes)
        self._lock = threading.RLock()
        self._hits = 0
        self._misses = 0

    def _make_key(self, user_id: str) -> str:
        """Create cache key from user ID"""
        return user_id

    def get(self, user_id: str) -> Optional[Dict[str, Any]]:
        """
        Get cached data for a user

        Args:
            user_id: User identifier

        Returns:
            Cached data dict if found and valid, None otherwise
        """
        key = self._make_key(user_id)

        with self._lock:
            if key in self._cache:
                data, expiry_time = self._cache[key]
                now = datetime.now(timezone.utc)

                if now < expiry_time:
                    # Cache hit - refresh TTL on access (sliding window)
                    self._cache[key] = (data, now + self._ttl)
                    self._hits += 1
                    app_logger.debug(f"Cache hit for {key} (total hits: {self._hits})")
                    return data.copy()  # Return a copy to prevent mutation
                else:
                    # Expired - remove from cache
                    del self._cache[key]
                    app_logger.debug(f"Cache expired for {key}")

            self._misses += 1
            app_logger.debug(f"Cache miss for {key} (total misses: {self._misses})")
            return None

    def set(self, user_id: str, data: Dict[str, Any]) -> None:
        """
        Cache data for a user

        Args:
            user_id: User identifier
            data: Data to cache
        """
        key = self._make_key(user_id)
        expiry_time = datetime.now(timezone.utc) + self._ttl

        with self._lock:
            self._cache[key] = (data.copy(), expiry_time)  # Store a copy
            app_logger.debug(f"Cached data for {key}, expires at {expiry_time}")

    def invalidate(self, user_id: str) -> bool:
        """
        Remove cached data for a user

        Args:
            user_id: User identifier

        Returns:
            True if entry was found and removed, False otherwise
        """
        key = self._make_key(user_id)

        with self._lock:
            if key in self._cache:
                del self._cache[key]
                app_logger.info(f"Invalidated cache for {key}")
                return True
            return False

    def clear(self) -> None:
        """Clear all cached entries"""
        with self._lock:
            count = len(self._cache)
            self._cache.clear()
            self._hits = 0
            self._misses = 0
            app_logger.info(f"Cleared {count} cache entries")

    def cleanup_expired(self) -> int:
        """
        Remove expired entries from the cache

        Returns:
            Number of entries removed
        """
        now = datetime.now(timezone.utc)
        removed = 0

        with self._lock:
            expired_keys = [
                key for key, (_, expiry) in self._cache.items() if expiry <= now
            ]

            for key in expired_keys:
                del self._cache[key]
                removed += 1

            if removed > 0:
                app_logger.debug(f"Cleaned up {removed} expired cache entries")

        return removed

    def get_stats(self) -> Dict[str, Any]:
        """
        Get cache statistics

        Returns:
            Dictionary with cache stats
        """
        with self._lock:
            total_requests = self._hits + self._misses
            hit_rate = (self._hits / total_requests * 100) if total_requests > 0 else 0

            return {
                "entries": len(self._cache),
                "hits": self._hits,
                "misses": self._misses,
                "hit_rate": round(hit_rate, 2),
                "ttl_minutes": self._ttl.total_seconds() / 60,
            }


# Global cache instance
_request_context_cache: Optional[RequestContextCache] = None


def get_request_context_cache() -> RequestContextCache:
    """Get the global request context cache instance"""
    global _request_context_cache
    if _request_context_cache is None:
        _request_context_cache = RequestContextCache()
    return _request_context_cache
