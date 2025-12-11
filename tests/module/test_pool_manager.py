"""
Module tests for database connection pool management.

Tests the connection pooling infrastructure including:
1. ThreadAwarePoolManager
2. DatabaseConfig
3. Connection acquisition and release
4. Thread and event loop isolation
"""

import pytest
import asyncio
import threading
from unittest.mock import patch, AsyncMock, MagicMock

from melting.core.infrastructure.pool_manager import (
    ThreadAwarePoolManager,
    DatabaseConfig,
    ManagedConnection
)


@pytest.mark.asyncio
async def test_database_config_creation():
    """Test DatabaseConfig dataclass creation"""
    config = DatabaseConfig(
        host="localhost",
        port=5432,
        database="testdb",
        user="testuser",
        password="testpass",
        min_size=5,
        max_size=20,
        command_timeout=60
    )

    assert config.host == "localhost"
    assert config.port == 5432
    assert config.database == "testdb"
    assert config.user == "testuser"
    assert config.password == "testpass"
    assert config.min_size == 5
    assert config.max_size == 20
    assert config.command_timeout == 60


@pytest.mark.asyncio
async def test_database_config_defaults():
    """Test DatabaseConfig default values"""
    config = DatabaseConfig(
        host="localhost",
        port=5432,
        database="testdb",
        user="testuser",
        password="testpass"
    )

    # Check defaults
    assert config.min_size == 5
    assert config.max_size == 20
    assert config.command_timeout == 60


@pytest.mark.asyncio
async def test_managed_connection_wrapper():
    """Test ManagedConnection wrapper behavior"""
    # Create mock pool and connection
    mock_pool = AsyncMock()
    mock_conn = AsyncMock()
    mock_pool.release = AsyncMock()

    # Create managed connection
    managed = ManagedConnection(mock_conn, mock_pool)

    # Test connection property
    assert managed.connection == mock_conn

    # Test release
    await managed.release()
    mock_pool.release.assert_called_once_with(mock_conn)

    # Test double release protection
    with pytest.raises(RuntimeError, match="already been released"):
        _ = managed.connection


@pytest.mark.asyncio
async def test_managed_connection_context_manager():
    """Test ManagedConnection as async context manager"""
    mock_pool = AsyncMock()
    mock_conn = AsyncMock()
    mock_pool.release = AsyncMock()

    managed = ManagedConnection(mock_conn, mock_pool)

    # Use as context manager
    async with managed as conn:
        assert conn == mock_conn

    # Should auto-release
    mock_pool.release.assert_called_once_with(mock_conn)


@pytest.mark.asyncio
async def test_pool_key_generation():
    """Test that pool keys are unique per thread/event loop"""
    # Get pool key in main thread/loop
    key1 = ThreadAwarePoolManager._get_pool_key()

    # Should be a tuple of (thread_id, loop_id)
    assert isinstance(key1, tuple)
    assert len(key1) == 2
    assert isinstance(key1[0], int)  # thread_id
    assert isinstance(key1[1], int)  # loop_id

    # Same thread/loop should get same key
    key2 = ThreadAwarePoolManager._get_pool_key()
    assert key1 == key2


@pytest.mark.asyncio
async def test_pool_isolation_across_event_loops():
    """Test that different event loops get different pools"""
    config = DatabaseConfig(
        host="localhost",
        port=5432,
        database="testdb",
        user="testuser",
        password="testpass"
    )

    with patch('asyncpg.create_pool', new_callable=AsyncMock) as mock_create_pool:
        # Create two different mock pools
        mock_pool1 = AsyncMock()
        mock_pool1._closed = False
        mock_pool2 = AsyncMock()
        mock_pool2._closed = False

        mock_create_pool.side_effect = [mock_pool1, mock_pool2]

        # Clear any existing pools
        ThreadAwarePoolManager._pools.clear()

        # Get pool in first event loop
        pool1 = await ThreadAwarePoolManager.get_pool(config)
        assert pool1 == mock_pool1

        # Run in new thread with new event loop (simulates different async context)
        import threading
        result = []

        def run_in_new_loop():
            new_loop = asyncio.new_event_loop()
            asyncio.set_event_loop(new_loop)
            try:
                async def get_pool():
                    return await ThreadAwarePoolManager.get_pool(config)

                pool2 = new_loop.run_until_complete(get_pool())
                result.append(pool2)
            finally:
                new_loop.close()

        thread = threading.Thread(target=run_in_new_loop)
        thread.start()
        thread.join()

        # Should create a new pool for the new event loop
        assert mock_create_pool.call_count == 2
        assert len(result) == 1
        assert result[0] == mock_pool2

        ThreadAwarePoolManager._pools.clear()


@pytest.mark.asyncio
async def test_pool_reuse_in_same_context():
    """Test that same thread/loop reuses the same pool"""
    config = DatabaseConfig(
        host="localhost",
        port=5432,
        database="testdb",
        user="testuser",
        password="testpass"
    )

    with patch('asyncpg.create_pool', new_callable=AsyncMock) as mock_create_pool:
        mock_pool = AsyncMock()
        mock_pool._closed = False
        mock_create_pool.return_value = mock_pool

        ThreadAwarePoolManager._pools.clear()

        # Get pool twice
        pool1 = await ThreadAwarePoolManager.get_pool(config)
        pool2 = await ThreadAwarePoolManager.get_pool(config)

        # Should create pool only once
        assert mock_create_pool.call_count == 1
        assert pool1 == pool2
        assert pool1 == mock_pool


@pytest.mark.asyncio
async def test_acquire_and_release_connection():
    """Test connection acquisition and release"""
    config = DatabaseConfig(
        host="localhost",
        port=5432,
        database="testdb",
        user="testuser",
        password="testpass"
    )

    with patch('asyncpg.create_pool', new_callable=AsyncMock) as mock_create_pool:
        mock_pool = AsyncMock()
        mock_pool._closed = False
        mock_conn = AsyncMock()
        mock_pool.acquire = AsyncMock(return_value=mock_conn)
        mock_pool.release = AsyncMock()
        mock_create_pool.return_value = mock_pool

        ThreadAwarePoolManager._pools.clear()

        # Acquire connection
        managed_conn = await ThreadAwarePoolManager.acquire_connection(config)

        # Should be ManagedConnection
        assert isinstance(managed_conn, ManagedConnection)
        assert managed_conn.connection == mock_conn
        mock_pool.acquire.assert_called_once()

        # Release connection
        await ThreadAwarePoolManager.release_connection(managed_conn)
        mock_pool.release.assert_called_once_with(mock_conn)


@pytest.mark.asyncio
async def test_pool_closes_on_shutdown():
    """Test that pools can be closed on shutdown"""
    config = DatabaseConfig(
        host="localhost",
        port=5432,
        database="testdb",
        user="testuser",
        password="testpass"
    )

    with patch('asyncpg.create_pool', new_callable=AsyncMock) as mock_create_pool:
        mock_pool = AsyncMock()
        mock_pool._closed = False
        mock_pool.close = AsyncMock()
        mock_create_pool.return_value = mock_pool

        ThreadAwarePoolManager._pools.clear()

        # Create a pool
        await ThreadAwarePoolManager.get_pool(config)
        assert len(ThreadAwarePoolManager._pools) == 1

        # Close specific pool
        await ThreadAwarePoolManager.close_pool()
        assert len(ThreadAwarePoolManager._pools) == 0
        mock_pool.close.assert_called_once()


@pytest.mark.asyncio
async def test_close_all_pools():
    """Test closing all pools at once"""
    config = DatabaseConfig(
        host="localhost",
        port=5432,
        database="testdb",
        user="testuser",
        password="testpass"
    )

    with patch('asyncpg.create_pool', new_callable=AsyncMock) as mock_create_pool:
        mock_pool = AsyncMock()
        mock_pool._closed = False
        mock_pool.close = AsyncMock()
        mock_create_pool.return_value = mock_pool

        ThreadAwarePoolManager._pools.clear()

        # Create a pool
        await ThreadAwarePoolManager.get_pool(config)
        assert len(ThreadAwarePoolManager._pools) == 1

        # Close all pools
        await ThreadAwarePoolManager.close_all_pools()
        assert len(ThreadAwarePoolManager._pools) == 0


@pytest.mark.asyncio
async def test_ssl_enabled_in_production():
    """Test that SSL is enabled in production environment"""
    config = DatabaseConfig(
        host="mydb.rds.amazonaws.com",
        port=5432,
        database="testdb",
        user="testuser",
        password="testpass"
    )

    with patch.dict('os.environ', {'ENVIRONMENT': 'production'}):
        with patch('asyncpg.create_pool', new_callable=AsyncMock) as mock_create_pool:
            mock_pool = AsyncMock()
            mock_pool._closed = False
            mock_create_pool.return_value = mock_pool

            ThreadAwarePoolManager._pools.clear()

            # Create pool in production
            await ThreadAwarePoolManager.get_pool(config)

            # Verify SSL was enabled
            call_kwargs = mock_create_pool.call_args[1]
            assert 'ssl' in call_kwargs
            assert call_kwargs['ssl'] is not None


@pytest.mark.asyncio
async def test_no_ssl_in_development():
    """Test that SSL is not required in development"""
    config = DatabaseConfig(
        host="localhost",
        port=5432,
        database="testdb",
        user="testuser",
        password="testpass"
    )

    # Clear ENVIRONMENT variable
    with patch.dict('os.environ', {}, clear=True):
        with patch('asyncpg.create_pool', new_callable=AsyncMock) as mock_create_pool:
            mock_pool = AsyncMock()
            mock_pool._closed = False
            mock_create_pool.return_value = mock_pool

            ThreadAwarePoolManager._pools.clear()

            # Create pool in development
            await ThreadAwarePoolManager.get_pool(config)

            # Verify SSL was not required
            call_kwargs = mock_create_pool.call_args[1]
            assert 'ssl' not in call_kwargs


@pytest.mark.asyncio
async def test_closed_pool_recreation():
    """Test that closed pools are recreated automatically"""
    config = DatabaseConfig(
        host="localhost",
        port=5432,
        database="testdb",
        user="testuser",
        password="testpass"
    )

    with patch('asyncpg.create_pool', new_callable=AsyncMock) as mock_create_pool:
        # First pool (will be marked as closed)
        mock_pool1 = AsyncMock()
        mock_pool1._closed = True

        # Second pool (new one)
        mock_pool2 = AsyncMock()
        mock_pool2._closed = False

        mock_create_pool.side_effect = [mock_pool1, mock_pool2]

        ThreadAwarePoolManager._pools.clear()

        # First call creates pool1
        pool1 = await ThreadAwarePoolManager.get_pool(config)
        assert pool1 == mock_pool1

        # Second call detects closed pool and creates pool2
        pool2 = await ThreadAwarePoolManager.get_pool(config)
        assert pool2 == mock_pool2
        assert mock_create_pool.call_count == 2


@pytest.mark.asyncio
async def test_pool_manager_thread_safety():
    """Test that pool manager is thread-safe"""
    config = DatabaseConfig(
        host="localhost",
        port=5432,
        database="testdb",
        user="testuser",
        password="testpass"
    )

    with patch('asyncpg.create_pool', new_callable=AsyncMock) as mock_create_pool:
        mock_pool = AsyncMock()
        mock_pool._closed = False
        mock_create_pool.return_value = mock_pool

        ThreadAwarePoolManager._pools.clear()

        # Simulate concurrent access from multiple threads
        results = []

        def thread_task():
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            try:
                pool = loop.run_until_complete(
                    ThreadAwarePoolManager.get_pool(config)
                )
                results.append(pool)
            finally:
                loop.close()

        threads = [threading.Thread(target=thread_task) for _ in range(3)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()

        # Each thread should get a pool (may be different pools)
        assert len(results) == 3
        # At least one pool should have been created
        assert mock_create_pool.call_count >= 1

        ThreadAwarePoolManager._pools.clear()
