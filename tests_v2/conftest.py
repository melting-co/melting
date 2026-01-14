"""
Pytest fixtures for Melting V2 tests

V2 Test Suite Configuration:
- Uses melting_test_v2 database (separate from V1)
- Imports from melting_v2 package
- No username field on users (email is identifier)
- Tracking tables: company_tracking, job_tracking, contact_tracking
- Renamed tables: outreach_messages, outreach_templates
"""
import os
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
from melting_v2.infra.database import acquire_connection, release_connection
from melting_v2.infra.pool_manager import ThreadAwarePoolManager
from melting_v2.core.dao.users_dao import users_dao
from melting_v2.core.dao.models import User


def pytest_configure(config):
    """Configure test environment"""
    # Detect if pytest capture is disabled (-s flag)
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
        # Truncate all tables in dependency order (CASCADE handles FKs)
        await conn.execute("TRUNCATE TABLE job_activities CASCADE")
        await conn.execute("TRUNCATE TABLE contact_activities CASCADE")
        await conn.execute("TRUNCATE TABLE outreach_messages CASCADE")
        await conn.execute("TRUNCATE TABLE contact_tracking CASCADE")
        await conn.execute("TRUNCATE TABLE job_tracking CASCADE")
        await conn.execute("TRUNCATE TABLE company_tracking CASCADE")
        await conn.execute("TRUNCATE TABLE sequences CASCADE")
        await conn.execute("TRUNCATE TABLE outreach_templates CASCADE")
        await conn.execute("TRUNCATE TABLE contacts CASCADE")
        await conn.execute("TRUNCATE TABLE jobs CASCADE")
        await conn.execute("TRUNCATE TABLE companies CASCADE")
        await conn.execute("TRUNCATE TABLE applications CASCADE")
        await conn.execute("TRUNCATE TABLE users CASCADE")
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
    """
    from melting_v2.core.auth.auth_utils import generate_password_hash

    expected_password = "TestPass123!"
    password_hash = generate_password_hash(expected_password)

    # Create user with email only (V2: no username)
    user = await users_dao.create(
        email="test@example.com",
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
    """
    from melting_v2.core.dao.companies_dao import companies_dao

    company = await companies_dao.create({
        "name": "Test Company",
        "domain": "testcompany.com",
        "website": "https://testcompany.com",
        "industry": "Technology",
        "company_size": "51-200",
        "location": "San Francisco, CA",
    })

    return company


@pytest.fixture
async def test_job(test_company):
    """
    Create a test job for tests that need job data.
    """
    from melting_v2.core.dao.companies_dao import companies_dao

    job = await companies_dao.create_job({
        "company_id": test_company.id,
        "title": "Software Engineer",
        "location": "San Francisco, CA",
        "department": "Engineering",
        "seniority": "senior",
        "remote_policy": "hybrid",
        "application_url": "https://testcompany.com/jobs/1",
        "source": "greenhouse",
    })

    return job


@pytest.fixture
async def test_contact(test_company):
    """
    Create a test contact for tests that need contact data.
    """
    from melting_v2.core.dao.companies_dao import companies_dao

    contact = await companies_dao.create_contact({
        "company_id": test_company.id,
        "first_name": "Alice",
        "last_name": "Smith",
        "email": "alice@testcompany.com",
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
    from melting_v2.core.dao.contact_tracking_dao import contact_tracking_dao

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
    from melting_v2.core.dao.contact_tracking_dao import contact_tracking_dao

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
    from melting_v2.core.dao.outreach_templates_dao import outreach_templates_dao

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
    """
    from melting_v2.core.auth.auth_utils import generate_password_hash

    user = await users_dao.create(
        email="other@example.com",
        password_hash=generate_password_hash("OtherPass123!"),
    )
    return user


@pytest.fixture
async def second_job(test_company):
    """
    Create a second job for multi-job tests.
    """
    from melting_v2.core.dao.companies_dao import companies_dao

    job = await companies_dao.create_job({
        "company_id": test_company.id,
        "title": "Senior Engineer",
        "location": "New York, NY",
        "department": "Engineering",
        "seniority": "senior",
        "remote_policy": "remote",
        "application_url": "https://testcompany.com/jobs/2",
        "source": "lever",
    })
    return job


@pytest.fixture
async def user_with_gmail(test_user):
    """
    Test user with Gmail OAuth connected.
    """
    from datetime import datetime, timezone, timedelta

    await users_dao.update_gmail_credentials(
        user_id=test_user.id,
        access_token_encrypted=b"test_access_token",
        refresh_token_encrypted=b"test_refresh_token",
        expires_at=datetime.now(timezone.utc) + timedelta(hours=1),
        gmail_email="testuser@gmail.com",
    )
    return test_user


@pytest.fixture
async def contact_with_email(test_company):
    """
    Contact with valid email for sending tests.
    """
    from melting_v2.core.dao.companies_dao import companies_dao

    contact = await companies_dao.create_contact({
        "company_id": test_company.id,
        "first_name": "Bob",
        "last_name": "Jones",
        "email": "bob@testcompany.com",
        "title": "VP Engineering",
        "source": "apollo",
    })
    return contact


@pytest.fixture
async def contact_without_email(test_company):
    """
    Contact without email (for error case tests).
    """
    from melting_v2.core.dao.companies_dao import companies_dao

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
    from melting_v2.core.dao.job_tracking_dao import job_tracking_dao

    tracking = await job_tracking_dao.track_job(
        user_id=test_user.id,
        job_id=test_job.id,
        status="saved",
    )
    return tracking


@pytest.fixture
async def existing_template(test_user):
    """
    Create an existing template for update/delete tests.
    """
    from melting_v2.core.dao.outreach_templates_dao import outreach_templates_dao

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
    from melting_v2.core.dao.outreach_messages_dao import outreach_messages_dao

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
    from melting_v2.core.dao.outreach_messages_dao import outreach_messages_dao

    message = await outreach_messages_dao.create(
        user_id=user_with_gmail.id,
        contact_id=contact_with_email.id,
        subject="Sent Subject",
        body="Sent body content",
        channel="email",
        direction="outbound",
        status="sent",
        gmail_message_id="msg_sent123",
        gmail_thread_id="thread_sent456",
    )
    # Mark as sent with timestamp
    await outreach_messages_dao.mark_sent(
        message_id=message.id,
        user_id=user_with_gmail.id,
        gmail_message_id="msg_sent123",
        gmail_thread_id="thread_sent456",
    )
    return message


# =============================================================================
# HTTP CLIENT FIXTURES
# =============================================================================


@pytest.fixture
async def client() -> AsyncGenerator[httpx.AsyncClient, None]:
    """
    HTTP client for integration tests that need to make requests to the app.

    Uses httpx.ASGITransport to test directly against the FastAPI app
    without needing a running server.
    """
    from melting_v2.api.servers.main import app

    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app),
        base_url="http://test",
        timeout=httpx.Timeout(120.0)
    ) as http_client:
        yield http_client
