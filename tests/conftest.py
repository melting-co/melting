"""
Pytest fixtures for Melting tests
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
# Using separate test database to prevent tests from affecting dev data
os.environ["DB_HOST"] = "localhost"
os.environ["DB_PORT"] = "5432"
os.environ["DB_NAME"] = "melting_test"
os.environ["DB_USER"] = "melting"
os.environ["DB_PASSWORD"] = "melting_dev_password"

# Set API keys for tests (dummy values - will be mocked in tests)
os.environ["APOLLO_API_KEY"] = "test-apollo-key"
os.environ["OPENAI_API_KEY"] = "test-openai-key"

from melting.core.infrastructure.database import acquire_connection, release_connection
from melting.core.infrastructure.pool_manager import ThreadAwarePoolManager
from melting.core.dao import users_dao
from melting.core.dao.models import User


def pytest_configure(config):
    """Configure test environment"""
    # Detect if pytest capture is disabled (-s flag)
    # When -s is used (via --test-output in run_tests.sh), test_runner will show detailed output
    # Otherwise, output is suppressed to keep test output clean
    capture_disabled = config.getoption("capture", "fd") == "no"
    os.environ["TEST_OUTPUT_MODE"] = "1" if capture_disabled else "0"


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
    Ensures user has admin privileges for admin endpoint tests.
    """
    from melting.core.auth.auth_manager import auth_manager
    from melting.core.auth.auth_utils import generate_password_hash
    from melting.core.exceptions import ValidationException

    expected_password = "TestPass123!"

    try:
        # Try to register new user
        # Password must meet strength requirements: 12+ chars, uppercase, lowercase, digit, special
        user = await auth_manager.register_user(
            username="testuser",
            email="test@example.com",
            password=expected_password
        )
    except ValidationException:
        # User already exists - retrieve and reset password to known value
        user = await users_dao.get_by_username("testuser")

        # Reset password to ensure it matches expected value
        password_hash = generate_password_hash(expected_password)
        await users_dao.update_password(user.id, password_hash)

        # Reset failed login attempts in case account was locked
        await users_dao.reset_failed_login(user.id)

    # Ensure testuser has admin privileges (needed for admin E2E tests)
    if not user.is_admin:
        await users_dao.set_admin_status(user.id, True)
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
            "password": "TestPass123!"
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

    Timeout is set to 120 seconds to accommodate slow operations like:
    - LLM extraction in webhook processing
    - Job board scraping
    """
    base_url = os.getenv("TEST_BASE_URL", "http://localhost:8001")
    async with httpx.AsyncClient(
        base_url=base_url,
        timeout=httpx.Timeout(120.0)  # 120 second timeout for slow operations
    ) as client:
        yield client


@pytest.fixture
async def authenticated_client(auth_token: str) -> AsyncGenerator[httpx.AsyncClient, None]:
    """
    Authenticated HTTP client for testing protected endpoints.
    Uses TEST_BASE_URL environment variable (defaults to http://localhost:8001 for test server).

    Timeout is set to 120 seconds to accommodate slow operations like:
    - Job board scraping
    - Apollo API calls for contact discovery
    - VCR cassette recording of external APIs
    """
    base_url = os.getenv("TEST_BASE_URL", "http://localhost:8001")
    async with httpx.AsyncClient(
        base_url=base_url,
        headers={"Authorization": f"Bearer {auth_token}"},
        timeout=httpx.Timeout(120.0)  # 120 second timeout for slow operations
    ) as client:
        yield client


@pytest.fixture(scope="session")
async def test_runner_session():
    """
    Session-scoped test runner with pre-configured environment.

    Setup runs ONCE at start of test session, then reused by all tests.
    Much faster than per-test setup.

    Creates:
    - 1 base company (TestCo Base)
    - 4 base jobs (Backend, Frontend, Full Stack, DevOps)
    - 3 base contacts (Alice, Bob, Carol)

    These resources are reused across tests via the restore pattern.

    Note: This fixture ensures testuser exists before attempting login.
    """
    from tests.e2e.test_runner import E2ETestRunner
    from melting.core.auth.auth_manager import auth_manager
    from melting.core.exceptions import ValidationException

    # Ensure test user exists (session-level, not dependent on function-scoped fixture)
    # Password must meet strength requirements: 12+ chars, uppercase, lowercase, digit, special
    try:
        await auth_manager.register_user(
            username="testuser",
            email="test@example.com",
            password="TestPass123!"
        )
    except ValidationException:
        # User already exists, that's fine
        pass

    # Ensure testuser has admin privileges (needed for admin E2E tests)
    user = await users_dao.get_by_username("testuser")
    if user and not user.is_admin:
        await users_dao.set_admin_status(user.id, True)

    base_url = os.getenv("TEST_BASE_URL", "http://localhost:8001")

    # Create authenticated client for setup
    # Get auth token via HTTP API
    async with httpx.AsyncClient(base_url=base_url) as client:
        response = await client.post(
            "/api/auth/login",
            json={
                "username": "testuser",
                "password": "TestPass123!"
            }
        )
        assert response.status_code == 200
        auth_token = response.json()["data"]["token"]

    # Create session-level authenticated client
    async with httpx.AsyncClient(
        base_url=base_url,
        headers={"Authorization": f"Bearer {auth_token}"}
    ) as session_client:
        runner = E2ETestRunner(session_client, base_url)
        await runner.setup_base_environment()
        yield runner


@pytest.fixture
async def test_runner(test_runner_session, authenticated_client):
    """
    Function-scoped test runner (one per test).

    Reuses session environment but provides isolation via restore pattern.
    Each test gets a fresh test runner with:
    - Access to pre-configured resources (company, jobs, contacts)
    - Restored job state (all jobs active)
    - Fresh timer

    Usage:
        async def test_feature(test_runner):
            # Use pre-configured resources
            company_id = test_runner.base_company_id
            job_id = test_runner.base_jobs[0]

            # Test the feature...
            response = await test_runner.authenticated_client.post(...)
    """
    # Copy session data to function-scoped runner
    # This allows each test to use its own authenticated_client
    test_runner_session.authenticated_client = authenticated_client

    # Restore to known state before each test
    await test_runner_session.restore_base_jobs()

    # Reset timer
    test_runner_session.start_test_timer()

    return test_runner_session
