"""
Pytest fixtures for Melting.io tests
Provides database, user, and HTTP client fixtures
"""
import asyncio
import os
import pytest
import httpx
from typing import AsyncGenerator

# Set test environment before any imports
os.environ["ENVIRONMENT"] = "test"
os.environ["DATABASE_URL"] = os.getenv(
    "TEST_DATABASE_URL",
    "postgresql://melting:melting@localhost:5432/melting_test"
)

from melting.core.common.database import acquire_connection, release_connection
from melting.core.common.pool_manager import ThreadAwarePoolManager
from melting.core.dao.system.users_dao import users_dao
from melting.core.dao.models import User


@pytest.fixture(autouse=True)
def clear_db_pools():
    """Clear database pools between tests to handle event loop changes"""
    yield
    # Clean up pools after each test
    ThreadAwarePoolManager.close_all_pools()


@pytest.fixture(scope="function", autouse=False)
async def clean_database():
    """
    Clean database before each test.
    Use this for tests that need a fresh database state.
    """
    # Acquire connection using thread-aware pool
    managed_conn = await acquire_connection()
    try:
        async with managed_conn as conn:
            await conn.execute("TRUNCATE users CASCADE")
    finally:
        await release_connection(managed_conn)

    yield

    # No cleanup after - pools are cleared by clear_db_pools fixture


@pytest.fixture
async def test_user(clean_database) -> User:
    """
    Create a test user for authentication tests.
    Automatically cleaned up by clean_database fixture.
    """
    from melting.core.auth.auth_manager import auth_manager

    user = await auth_manager.register_user(
        username="testuser",
        email="test@example.com",
        password="testpass123"
    )
    return user


@pytest.fixture
async def auth_token(test_user: User, http_client: httpx.AsyncClient) -> str:
    """
    Get authentication token for test user via HTTP API.
    Use this for testing protected endpoints.
    """
    response = await http_client.post(
        "/api/auth/login",
        json={
            "username": "testuser",
            "password": "testpass123"
        }
    )
    assert response.status_code == 200
    data = response.json()
    return data["data"]["token"]


@pytest.fixture
async def http_client() -> AsyncGenerator[httpx.AsyncClient, None]:
    """
    HTTP client for E2E tests.
    Automatically closes after test.
    Uses TEST_BASE_URL environment variable (defaults to http://localhost:8001 for test server).
    """
    base_url = os.getenv("TEST_BASE_URL", "http://localhost:8001")
    async with httpx.AsyncClient(base_url=base_url) as client:
        yield client


@pytest.fixture
async def authenticated_client(auth_token: str) -> AsyncGenerator[httpx.AsyncClient, None]:
    """
    Authenticated HTTP client for testing protected endpoints.
    Uses TEST_BASE_URL environment variable (defaults to http://localhost:8001 for test server).
    """
    base_url = os.getenv("TEST_BASE_URL", "http://localhost:8001")
    async with httpx.AsyncClient(
        base_url=base_url,
        headers={"Authorization": f"Bearer {auth_token}"}
    ) as client:
        yield client
