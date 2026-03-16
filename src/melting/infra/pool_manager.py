"""
Thread-aware database connection pool manager for Melting
Handles multiple event loops gracefully
"""
import asyncio
import os
import ssl
import threading
from dataclasses import dataclass
from typing import Dict, Optional, Tuple

import asyncpg

from melting.core.exceptions import SystemOperationException
from melting.infra.logging import app_logger

# Timeout for acquiring a connection from the pool (seconds)
POOL_ACQUIRE_TIMEOUT = 10.0


@dataclass
class DatabaseConfig:
    """Database connection configuration"""
    host: str
    port: int
    database: str
    user: str
    password: str
    min_size: int = 5
    max_size: int = 20
    command_timeout: int = 60


class ManagedConnection:
    """Wrapper for database connections with automatic cleanup"""

    def __init__(self, connection: asyncpg.Connection, pool: asyncpg.Pool):
        self._connection = connection
        self._pool = pool
        self._released = False

    @property
    def connection(self) -> asyncpg.Connection:
        """Get the underlying asyncpg connection"""
        if self._released:
            raise RuntimeError("Connection has already been released")
        return self._connection

    async def release(self):
        """Release connection back to pool"""
        if not self._released:
            await self._pool.release(self._connection)
            self._released = True

    async def __aenter__(self):
        return self._connection

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        await self.release()


class ThreadAwarePoolManager:
    """
    Manages database connection pools per thread and event loop.

    This ensures that each thread/event loop combination gets its own pool,
    preventing "Event loop is closed" errors in tests and async contexts.
    """

    # Class-level storage: {(thread_id, loop_id): pool}
    _pools: Dict[Tuple[int, int], asyncpg.Pool] = {}
    _lock = threading.Lock()

    @classmethod
    def _get_pool_key(cls) -> Tuple[int, int]:
        """Get unique key for current thread and event loop"""
        thread_id = threading.get_ident()
        try:
            loop = asyncio.get_running_loop()
            loop_id = id(loop)
        except RuntimeError:
            # No running loop
            loop_id = 0
        return (thread_id, loop_id)

    @classmethod
    async def _create_pool(cls, config: DatabaseConfig) -> asyncpg.Pool:
        """Create a new connection pool"""
        params = {}

        # Enable SSL for production
        if os.getenv("ENVIRONMENT") == "production":
            ssl_context = ssl.create_default_context()
            params["ssl"] = ssl_context

        pool = await asyncpg.create_pool(
            host=config.host,
            port=config.port,
            database=config.database,
            user=config.user,
            password=config.password,
            min_size=config.min_size,
            max_size=config.max_size,
            command_timeout=config.command_timeout,
            **params
        )

        return pool

    @classmethod
    async def get_pool(cls, config: DatabaseConfig) -> asyncpg.Pool:
        """
        Get or create a pool for the current thread/event loop.

        This method is thread-safe and event-loop-aware.
        """
        pool_key = cls._get_pool_key()

        # Check if pool exists for this thread/loop
        with cls._lock:
            pool = cls._pools.get(pool_key)

        # If pool exists and is not closed, return it
        if pool is not None:
            try:
                # Test if pool is still usable
                if not pool._closed:
                    return pool
            except Exception as e:
                # Pool status check failed - will create new pool
                app_logger.debug(f"Pool status check failed, creating new pool: {e}")

            # Pool is closed, remove it
            with cls._lock:
                cls._pools.pop(pool_key, None)

        # Create new pool
        pool = await cls._create_pool(config)

        # Store it
        with cls._lock:
            cls._pools[pool_key] = pool

        return pool

    @classmethod
    async def acquire_connection(cls, config: DatabaseConfig) -> ManagedConnection:
        """
        Acquire a connection from the pool.

        Returns a ManagedConnection that must be released when done.
        """
        pool = await cls.get_pool(config)
        try:
            conn = await asyncio.wait_for(pool.acquire(), timeout=POOL_ACQUIRE_TIMEOUT)
        except asyncio.TimeoutError:
            app_logger.error(
                f"Database connection pool exhausted - could not acquire connection "
                f"within {POOL_ACQUIRE_TIMEOUT}s (pool size: {pool.get_size()}/{pool.get_max_size()})"
            )
            raise SystemOperationException(
                "Database connection pool exhausted - please try again in a moment"
            )
        return ManagedConnection(conn, pool)

    @classmethod
    async def release_connection(cls, managed_conn: ManagedConnection):
        """Release a managed connection back to its pool"""
        await managed_conn.release()

    @classmethod
    async def close_pool(cls, thread_id: Optional[int] = None, loop_id: Optional[int] = None):
        """
        Close a specific pool or the current thread/loop's pool.
        """
        if thread_id is None or loop_id is None:
            pool_key = cls._get_pool_key()
        else:
            pool_key = (thread_id, loop_id)

        with cls._lock:
            pool = cls._pools.pop(pool_key, None)

        if pool:
            await pool.close()

    @classmethod
    async def close_all_pools(cls):
        """
        Close all pools asynchronously.

        Use this in async test teardown or application shutdown.
        Properly awaits all pool closures to ensure connections are released.
        """
        with cls._lock:
            pools = list(cls._pools.values())
            cls._pools.clear()

        # Close all pools and wait for completion
        for pool in pools:
            try:
                await pool.close()
            except Exception as e:
                # Log error but continue closing other pools during shutdown
                app_logger.error(f"Failed to close pool during shutdown: {e}", exc_info=True)
