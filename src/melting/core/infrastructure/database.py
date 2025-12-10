"""
Thread-aware database connection management for Melting.io.
PostgreSQL only - no multi-database abstraction needed.

Uses ThreadAwarePoolManager to handle multiple event loops gracefully.
"""
import os

from melting.core.infrastructure.pool_manager import (
    DatabaseConfig,
    ManagedConnection,
    ThreadAwarePoolManager,
)


def get_db_config_from_env() -> DatabaseConfig:
    """Get database configuration from environment variables"""
    db_host = os.getenv("DB_HOST")
    db_port = os.getenv("DB_PORT")
    db_name = os.getenv("DB_NAME")
    db_user = os.getenv("DB_USER")
    db_password = os.getenv("DB_PASSWORD")

    if not all([db_host, db_port, db_name, db_user, db_password]):
        raise Exception("Database environment variables not set (DB_HOST, DB_PORT, DB_NAME, DB_USER, DB_PASSWORD)")

    # Read pool size from environment or use defaults
    min_size = int(os.getenv("DB_POOL_MIN_SIZE", "5"))
    max_size = int(os.getenv("DB_POOL_MAX_SIZE", "20"))
    command_timeout = int(os.getenv("DB_POOL_COMMAND_TIMEOUT", "60"))

    return DatabaseConfig(
        host=db_host,
        port=int(db_port),
        database=db_name,
        user=db_user,
        password=db_password,
        min_size=min_size,
        max_size=max_size,
        command_timeout=command_timeout
    )


async def acquire_connection() -> ManagedConnection:
    """
    Acquire a database connection from the thread-aware pool.

    Returns a ManagedConnection that must be released when done.
    This automatically handles event loop changes.
    """
    config = get_db_config_from_env()
    return await ThreadAwarePoolManager.acquire_connection(config)


async def release_connection(conn: ManagedConnection):
    """Release a managed connection back to its pool"""
    await ThreadAwarePoolManager.release_connection(conn)


# Startup/shutdown hooks for FastAPI
async def startup_database():
    """Initialize database pool on startup"""
    # Create initial pool
    config = get_db_config_from_env()
    await ThreadAwarePoolManager.get_pool(config)
    print("✓ Database connection pool initialized")


async def shutdown_database():
    """Close all database pools on shutdown"""
    await ThreadAwarePoolManager.close_all_pools()
    print("✓ Database connection pools closed")
