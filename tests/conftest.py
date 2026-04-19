"""
Pytest fixtures for Melting tests

Test Suite Configuration:
- Uses melting_test_v2 database
- Imports from melting package
- No username field on users (email is identifier)
- Tracking tables: company_tracking, job_tracking, contact_tracking
- Outreach tables: outreach_messages, outreach_templates
- Fixtures use UUIDs for unique data (enables parallel test execution)
"""
import os
import uuid
import pytest
import httpx
from typing import AsyncGenerator

# Set test environment before any imports
os.environ["ENVIRONMENT"] = "test"

# Set individual database environment variables for V2 tests
# Using separate test database to prevent tests from affecting dev data
os.environ["DB_HOST"] = "localhost"
os.environ["DB_PORT"] = "5432"
os.environ["DB_NAME"] = "melting_test_v2"  # V2 uses separate database
os.environ["DB_USER"] = "melting"
os.environ["DB_PASSWORD"] = "melting_dev_password"

# Set API keys for tests (dummy values - will be mocked in tests)
os.environ["APOLLO_API_KEY"] = "test-apollo-key"
os.environ["OPENAI_API_KEY"] = "test-openai-key"

# Import V2 infrastructure after environment is set
from melting.infra.database import acquire_connection, release_connection
from melting.infra.pool_manager import ThreadAwarePoolManager
from melting.core.dao.users_dao import users_dao
from melting.core.models.entities import User


def pytest_configure(config):
    """Configure test environment"""
    # Detect if pytest capture is disabled (-s flag)
    capture_disabled = config.getoption("capture", "fd") == "no"
    os.environ["TEST_OUTPUT_MODE"] = "1" if capture_disabled else "0"

    # Register event bus handlers (normally done in app lifespan)
    from melting.core.event_subscriptions import register_event_handlers
    from melting.core.events import event_bus
    if event_bus.handler_count == 0:
        register_event_handlers()


@pytest.fixture(autouse=True)
async def clear_db_pools():
    """Clear database pools between tests to handle event loop changes."""
    yield
    await ThreadAwarePoolManager.close_all_pools()


@pytest.fixture
async def clean_database():
    """
    Clean database fixture for integration tests.

    This fixture truncates tables to ensure test isolation for integration tests
    that test managers and DAOs against the real database.

    V2 Tables:
    - Core entities: users, companies, contacts, jobs
    - Tracking: company_tracking, job_tracking, contact_tracking
    - Outreach: sequences, outreach_messages, outreach_templates
    - Activities: job_activities, contact_activities
    - Admin: applications

    Usage: Add as parameter to integration test functions that need clean database.
    """
    managed_conn = await acquire_connection()
    try:
        conn = managed_conn.connection
        # Truncate all tables in a single statement (CASCADE handles FKs)
        await conn.execute("""
            TRUNCATE TABLE
                gmail_test_requests,
                interviews,
                pending_signals,
                signals,
                scraper_runs,
                job_activities,
                contact_activities,
                outreach_messages,
                contact_tracking,
                job_tracking,
                company_tracking,
                sequences,
                outreach_templates,
                contacts,
                jobs,
                companies,
                signup_applications,
                user_tasks,
                external_api_usage,
                chat_messages,
                agent_runs,
                chat_sessions,
                users
            CASCADE
        """)
        # Reset platform credits (single-row table, don't truncate)
        await conn.execute("""
            INSERT INTO platform_credits (id, balance_cents, initial_balance_cents)
            VALUES (1, 0, 0)
            ON CONFLICT (id) DO UPDATE SET balance_cents = 0, initial_balance_cents = 0, updated_at = NOW()
        """)
        yield
    finally:
        await release_connection(managed_conn)


@pytest.fixture
async def test_user(clean_database) -> User:
    """
    Create test user for authentication tests.

    V2 Schema Changes:
    - No username field (email is the sole identifier)
    - Password hash for 'TestPass123!' (bcrypt)
    - Uses UUID suffix for parallel test isolation
    """
    from melting.core.auth.auth_utils import generate_password_hash

    unique_id = uuid.uuid4().hex[:8]
    expected_password = "TestPass123!"
    password_hash = generate_password_hash(expected_password)

    # Create user with unique email (enables parallel test execution)
    user = await users_dao.create(
        email=f"test_{unique_id}@example.com",
        password_hash=password_hash,
    )

    # Set user info (first_name, last_name)
    await users_dao.update_user_info(
        user_id=user.id,
        first_name="Test",
        last_name="User",
    )

    # Set admin status for admin endpoint tests
    await users_dao.set_admin_status(user.id, True)

    # Fetch updated user with admin status and user info
    user = await users_dao.get_by_id(user.id)

    return user


@pytest.fixture
async def test_company(clean_database):
    """
    Create a test company for tests that need company data.
    Uses UUID suffix for parallel test isolation.
    """
    from melting.core.dao.companies_dao import companies_dao

    unique_id = uuid.uuid4().hex[:8]
    company = await companies_dao.create({
        "name": f"Test Company {unique_id}",
        "domain": f"testcompany-{unique_id}.com",
        "website": f"https://testcompany-{unique_id}.com",
        "industry": "Technology",
        "company_size": "51-200",
        "location": "San Francisco, CA",
    })

    return company


@pytest.fixture
async def test_job(test_company):
    """
    Create a test job for tests that need job data.
    Uses company's unique domain for application URL.
    """
    from melting.core.dao.companies_dao import companies_dao

    job = await companies_dao.create_job({
        "company_id": test_company.id,
        "title": "Software Engineer",
        "location": "San Francisco, CA",
        "department": "Engineering",
        "seniority": "senior",
        "remote_policy": "hybrid",
        "application_url": f"https://{test_company.domain}/jobs/1",
        "source": "greenhouse",
    })

    return job


@pytest.fixture
async def test_contact(test_company):
    """
    Create a test contact for tests that need contact data.
    Uses company's unique domain for email.
    """
    from melting.core.dao.companies_dao import companies_dao

    contact = await companies_dao.create_contact({
        "company_id": test_company.id,
        "first_name": "Alice",
        "last_name": "Smith",
        "email": f"alice@{test_company.domain}",
        "title": "Engineering Manager",
        "department": "engineering",
        "seniority": "manager",
        "source": "apollo",
    })

    return contact


@pytest.fixture
async def test_sequence(test_user, test_company):
    """
    Create a test sequence for tests that need sequence data (no templates).
    For enrollment tests that need templates, use test_sequence_with_template.
    """
    from melting.core.dao.contact_tracking_dao import contact_tracking_dao

    sequence = await contact_tracking_dao.create_sequence(
        user_id=test_user.id,
        company_id=test_company.id,
        name="Test Outreach Sequence",
        steps=[
            {"step_number": 1, "delay_days": 0, "template_id": None, "description": "Initial outreach"},
            {"step_number": 2, "delay_days": 3, "template_id": None, "description": "Follow-up 1"},
            {"step_number": 3, "delay_days": 7, "template_id": None, "description": "Final follow-up"},
        ],
        status="draft",
    )

    return sequence


@pytest.fixture
async def test_sequence_with_template(test_user, test_company, test_template):
    """
    Create a test sequence with templates on steps (required for enrollment).
    """
    from melting.core.dao.contact_tracking_dao import contact_tracking_dao

    sequence = await contact_tracking_dao.create_sequence(
        user_id=test_user.id,
        company_id=test_company.id,
        name="Test Outreach Sequence With Template",
        steps=[
            {"step_number": 1, "delay_days": 0, "template_id": test_template.id, "description": "Initial outreach"},
            {"step_number": 2, "delay_days": 3, "template_id": test_template.id, "description": "Follow-up 1"},
            {"step_number": 3, "delay_days": 7, "template_id": test_template.id, "description": "Final follow-up"},
        ],
        status="active",
    )

    return sequence


@pytest.fixture
async def test_template(test_user):
    """
    Create a test template for tests that need template data.
    """
    from melting.core.dao.outreach_templates_dao import outreach_templates_dao

    template = await outreach_templates_dao.create(
        user_id=test_user.id,
        name="Test Template",
        subject="Hello {{first_name}}",
        body="Hi {{first_name}},\n\nI wanted to reach out about {{company_name}}.\n\nBest,\n{{sender_name}}",
        channel="email",
        category="initial",
    )

    return template


# =============================================================================
# MANAGER TEST FIXTURES
# =============================================================================


@pytest.fixture
async def second_user(clean_database) -> User:
    """
    Create a second user for ownership/permission tests.
    Uses UUID suffix for parallel test isolation.
    """
    from melting.core.auth.auth_utils import generate_password_hash

    unique_id = uuid.uuid4().hex[:8]
    user = await users_dao.create(
        email=f"other_{unique_id}@example.com",
        password_hash=generate_password_hash("OtherPass123!"),
    )
    return user


@pytest.fixture
async def second_job(test_company):
    """
    Create a second job for multi-job tests.
    Uses company's unique domain for application URL.
    """
    from melting.core.dao.companies_dao import companies_dao

    job = await companies_dao.create_job({
        "company_id": test_company.id,
        "title": "Senior Engineer",
        "location": "New York, NY",
        "department": "Engineering",
        "seniority": "senior",
        "remote_policy": "remote",
        "application_url": f"https://{test_company.domain}/jobs/2",
        "source": "lever",
    })
    return job


@pytest.fixture
async def user_with_gmail(test_user):
    """
    Test user with Gmail OAuth connected.
    Uses UUID suffix for parallel test isolation.
    """
    from datetime import datetime, timezone, timedelta

    unique_id = uuid.uuid4().hex[:8]
    await users_dao.update_gmail_credentials(
        user_id=test_user.id,
        access_token_encrypted=b"test_access_token",
        refresh_token_encrypted=b"test_refresh_token",
        expires_at=datetime.now(timezone.utc) + timedelta(hours=1),
        gmail_email=f"testuser_{unique_id}@gmail.com",
    )
    return test_user


@pytest.fixture
async def contact_with_email(test_company):
    """
    Contact with valid email for sending tests.
    Uses company's unique domain for email.
    """
    from melting.core.dao.companies_dao import companies_dao

    contact = await companies_dao.create_contact({
        "company_id": test_company.id,
        "first_name": "Bob",
        "last_name": "Jones",
        "email": f"bob@{test_company.domain}",
        "title": "VP Engineering",
        "source": "apollo",
    })
    return contact


@pytest.fixture
async def contact_without_email(test_company):
    """
    Contact without email (for error case tests).
    """
    from melting.core.dao.companies_dao import companies_dao

    contact = await companies_dao.create_contact({
        "company_id": test_company.id,
        "first_name": "NoEmail",
        "last_name": "Person",
        "email": None,
        "title": "Unknown",
        "source": "manual",
    })
    return contact


@pytest.fixture
async def tracked_job(test_user, test_job):
    """
    Create a tracked job for status update tests.
    """
    from melting.core.dao.job_tracking_dao import job_tracking_dao

    tracking = await job_tracking_dao.track_job(
        user_id=test_user.id,
        job_id=test_job.id,
        status="saved",
    )
    return tracking


@pytest.fixture
async def tracked_contact(test_user, test_contact):
    """
    Create a tracked contact for contact tracking tests.
    """
    from melting.core.dao.contact_tracking_dao import contact_tracking_dao

    tracking = await contact_tracking_dao.track_contact(
        user_id=test_user.id,
        contact_id=test_contact.id,
    )
    return tracking


@pytest.fixture
async def existing_template(test_user):
    """
    Create an existing template for update/delete tests.
    """
    from melting.core.dao.outreach_templates_dao import outreach_templates_dao

    template = await outreach_templates_dao.create(
        user_id=test_user.id,
        name="Existing Template",
        subject="Hello {{first_name}}",
        body="Hi {{first_name}},\n\nI wanted to reach out about {{company_name}}.\n\nBest,\n{{sender_name}}",
        channel="email",
        category="initial",
    )
    return template


@pytest.fixture
async def existing_draft(user_with_gmail, contact_with_email):
    """
    Create an existing draft message for send/update tests.
    """
    from melting.core.dao.outreach_messages_dao import outreach_messages_dao

    draft = await outreach_messages_dao.create(
        user_id=user_with_gmail.id,
        contact_id=contact_with_email.id,
        subject="Draft Subject",
        body="Draft body content",
        channel="email",
        direction="outbound",
        status="draft",
    )
    return draft


@pytest.fixture
async def sent_message(user_with_gmail, contact_with_email):
    """
    Create a sent message for query tests.
    """
    from melting.core.dao.outreach_messages_dao import outreach_messages_dao

    message = await outreach_messages_dao.create(
        user_id=user_with_gmail.id,
        contact_id=contact_with_email.id,
        subject="Sent Subject",
        body="Sent body content",
        channel="email",
        direction="outbound",
        status="sent",
        external_message_id="msg_sent123",
        external_thread_id="thread_sent456",
    )
    # Mark as sent with timestamp
    await outreach_messages_dao.mark_sent(
        message_id=message.id,
        user_id=user_with_gmail.id,
        external_message_id="msg_sent123",
        external_thread_id="thread_sent456",
    )
    return message


@pytest.fixture
def mock_channel_auth():
    """Mock EmailChannelHandler's auth check for integration tests."""
    from unittest.mock import AsyncMock, patch

    with patch("melting.core.outreach.channels.email_handler.user_manager") as mock_um:
        mock_um.get_valid_gmail_credentials = AsyncMock(
            return_value=("test_access_token", "testuser@gmail.com")
        )
        yield mock_um


@pytest.fixture
def mock_channel_send():
    """Mock EmailChannelHandler's dependencies for sending in integration tests."""
    from unittest.mock import AsyncMock, patch

    with patch("melting.core.outreach.channels.email_handler.gmail_client") as mock_gmail, \
         patch("melting.core.outreach.channels.email_handler.user_manager") as mock_um:
        mock_um.get_valid_gmail_credentials = AsyncMock(
            return_value=("test_access_token", "testuser@gmail.com")
        )
        mock_gmail.send_email = AsyncMock(return_value={
            "gmail_message_id": "msg_abc123",
            "gmail_thread_id": "thread_xyz789",
        })
        yield {"gmail": mock_gmail, "user_manager": mock_um}


@pytest.fixture
async def client() -> AsyncGenerator[httpx.AsyncClient, None]:
    """
    HTTP client for integration tests that need to make requests to the app.

    Uses httpx.ASGITransport to test directly against the FastAPI app
    without needing a running server.
    """
    from melting.api.servers.main import app

    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app),
        base_url="http://test",
        timeout=httpx.Timeout(120.0)
    ) as http_client:
        yield http_client


# =============================================================================
# FAKE API SERVER FIXTURE
# =============================================================================


def _wait_for_fake_api_health(max_attempts: int = 20, delay: float = 0.25) -> bool:
    """Poll fake API health endpoint until ready or timeout."""
    import time

    for _ in range(max_attempts):
        if _check_fake_api_health():
            return True
        time.sleep(delay)
    return False


def _check_fake_api_health() -> bool:
    """Check if fake API server is healthy. Returns False if not ready yet."""
    try:
        response = httpx.get("http://localhost:4001/health", timeout=1.0)
        return response.status_code == 200
    except httpx.RequestError:
        # Server not ready yet - this is expected during startup
        return False


@pytest.fixture(scope="session")
def fake_api_server():
    """Start fake API server for the test session.

    Uses subprocess for process isolation. Automatically terminates
    on test completion or crash.
    """
    import subprocess

    # Set environment variables for tests using fake API
    # Note: APOLLO_BASE_URL must include /api/v1 since client appends endpoints directly
    os.environ["APOLLO_BASE_URL"] = "http://localhost:4001/apollo/api/v1"
    os.environ["SCRAPER_SERVICE_URL"] = "http://localhost:4001/scraper"
    os.environ["SCRAPER_AUTH_TOKEN"] = "fake-test-token"
    os.environ["APOLLO_MONTHLY_CREDITS"] = "1000"
    os.environ["APOLLO_PER_USER_CREDITS"] = "100"

    # Start server process
    process = subprocess.Popen(
        ["python", "-m", "tests.fakeapi.server"],
        stdout=open("logs/fakeapi.log", "w"),
        stderr=subprocess.STDOUT,
    )

    # Wait for server to be ready
    if not _wait_for_fake_api_health():
        process.terminate()
        raise RuntimeError("Fake API server failed to start")

    yield  # Tests run here

    # Cleanup - always runs, even on crash
    process.terminate()
    try:
        process.wait(timeout=5)
    except subprocess.TimeoutExpired:
        process.kill()
        process.wait()
