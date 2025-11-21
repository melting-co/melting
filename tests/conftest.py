"""
Pytest fixtures for Melting.io tests
Provides database, user, and HTTP client fixtures
"""
import asyncio
import os
import pytest
import httpx
import sys
from typing import AsyncGenerator

# Set test environment before any imports
os.environ["ENVIRONMENT"] = "test"

# Set individual database environment variables for tests
# Using same database as dev (DataLinx pattern: data isolation via user/company IDs)
os.environ["DB_HOST"] = "localhost"
os.environ["DB_PORT"] = "5432"
os.environ["DB_NAME"] = "melting_db"
os.environ["DB_USER"] = "melting"
os.environ["DB_PASSWORD"] = "melting_dev_password"

# Set API keys for tests (dummy values - will be mocked in tests)
os.environ["APOLLO_API_KEY"] = "test-apollo-key"
os.environ["OPENAI_API_KEY"] = "test-openai-key"

from melting.core.common.database import acquire_connection, release_connection
from melting.core.common.pool_manager import ThreadAwarePoolManager
from melting.core.dao import users_dao
from melting.core.dao.models import User


class ProgressBarPlugin:
    """
    Pytest plugin for DataLinx-style progress bar display.
    Works with pytest -q mode to show grouped dots.
    """

    def __init__(self):
        self.total_tests = 0
        self.passed = 0
        self.failed = 0
        self.skipped = 0
        self.module_count = 0
        self.e2e_count = 0

    def pytest_collection_modifyitems(self, items):
        """Called after test collection - reorder to run module tests first"""
        self.total_tests = len(items)

        # Separate module and e2e tests
        module_tests = [item for item in items if '/module/' in str(item.fspath)]
        e2e_tests = [item for item in items if '/e2e/' in str(item.fspath)]

        self.module_count = len(module_tests)
        self.e2e_count = len(e2e_tests)

        # Reorder: module tests first, then e2e tests
        items[:] = module_tests + e2e_tests

    def pytest_runtest_logreport(self, report):
        """Track test results"""
        if report.when == 'call':
            if report.passed:
                self.passed += 1
            elif report.failed:
                self.failed += 1
            elif report.skipped:
                self.skipped += 1

    def pytest_sessionfinish(self, session, exitstatus):
        """Print progress bar after pytest's summary"""
        if self.total_tests > 0:
            progress = 100.0
            bar_length = 40
            bar = '█' * bar_length

            # Build status string
            status_parts = [f"✓{self.passed}"]
            if self.failed > 0:
                status_parts.append(f"✗{self.failed}")
            if self.skipped > 0:
                status_parts.append(f"S{self.skipped}")
            status_str = " ".join(status_parts)

            # Print progress bar before pytest's summary
            print(f"\n[{bar}] {progress:5.1f}% | {status_str}")


def pytest_configure(config):
    """Register the progress bar plugin"""
    config.pluginmanager.register(ProgressBarPlugin(), "progress_bar")


def pytest_addoption(parser):
    """Add custom command line options"""
    parser.addoption(
        "--no-progress",
        action="store_true",
        default=False,
        help="Disable progress bar (show full test output)"
    )


@pytest.fixture(autouse=True)
async def clear_db_pools():
    """Clear database pools between tests to handle event loop changes"""
    yield
    # Clean up pools after each test
    await ThreadAwarePoolManager.close_all_pools()


@pytest.fixture
async def clean_database():
    """
    Clean database fixture for MODULE tests only.

    This fixture truncates tables to ensure test isolation for module tests
    that test individual components. E2E tests should NOT use this fixture -
    they use unique identifiers (timestamps) for isolation instead.

    Usage: Add as parameter to module test functions that need clean database.
    """
    managed_conn = await acquire_connection()
    try:
        # Access the underlying connection
        conn = managed_conn.connection
        # Truncate all tables (including users for clean state)
        # testuser will be recreated by test_user fixture if needed
        await conn.execute("TRUNCATE TABLE jobs CASCADE")
        await conn.execute("TRUNCATE TABLE companies CASCADE")
        await conn.execute("TRUNCATE TABLE contacts CASCADE")
        await conn.execute("TRUNCATE TABLE users CASCADE")
        yield
    finally:
        await release_connection(managed_conn)


@pytest.fixture
async def test_user() -> User:
    """
    Create or retrieve test user for authentication tests.
    User persists across tests - using consistent username/password.
    """
    from melting.core.auth.auth_manager import auth_manager
    from melting.core.exceptions import ValidationException

    try:
        # Try to register new user
        user = await auth_manager.register_user(
            username="testuser",
            email="test@example.com",
            password="testpass123"
        )
    except ValidationException:
        # User already exists, just retrieve it
        from melting.core.dao import users_dao
        user = await users_dao.get_by_username("testuser")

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
