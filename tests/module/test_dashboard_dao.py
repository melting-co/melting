"""Module tests for PipelineDAO dashboard methods

Integration tests that use clean_database fixture.
Tests dashboard statistics aggregation across entities.
"""
import pytest
from datetime import datetime
import uuid

from melting.core.dao import companies_dao, jobs_dao, contacts_dao
from melting.core.dao.pipeline_dao import pipeline_dao
from melting.core.dao.base_dao import BaseDAO


# =============================================================================
# Helper for direct SQL inserts (bypasses managers for test setup)
# =============================================================================

class TestSetupDAO(BaseDAO):
    """Helper DAO for test setup - inserts directly into linking tables"""

    async def link_user_company(self, user_id: str, company_id: str, status: str):
        """Insert into user_companies table"""
        async def query(conn):
            await conn.execute(
                """
                INSERT INTO user_companies (user_id, company_id, status)
                VALUES ($1, $2, $3)
                """,
                user_id,
                company_id,
                status
            )
        return await self._execute_query(query, "Failed to link user to company")

    async def link_user_job(self, user_id: str, job_id: str, status: str):
        """Insert into user_jobs table"""
        async def query(conn):
            await conn.execute(
                """
                INSERT INTO user_jobs (user_id, job_id, status)
                VALUES ($1, $2, $3)
                """,
                user_id,
                job_id,
                status
            )
        return await self._execute_query(query, "Failed to link user to job")

    async def create_sequence_and_enroll(self, user_id: str, company_id: str, contact_id: str, status: str = "active"):
        """Create a sequence and enroll a contact for testing"""
        async def query(conn):
            # Create sequence
            sequence_row = await conn.fetchrow(
                """
                INSERT INTO company_sequences (user_id, company_id, name, template_type, status, personalization_level, steps)
                VALUES ($1, $2, 'Test Sequence', 'standard_outreach', 'active', 'light', '[]'::jsonb)
                RETURNING id
                """,
                user_id,
                company_id
            )
            sequence_id = sequence_row["id"]
            # Enroll contact
            await conn.execute(
                """
                INSERT INTO sequence_enrollments (sequence_id, contact_id, status, current_step)
                VALUES ($1, $2, $3, 1)
                """,
                sequence_id,
                contact_id,
                status
            )
        return await self._execute_query(query, "Failed to create sequence enrollment")


test_setup_dao = TestSetupDAO()


# =============================================================================
# Fixtures
# =============================================================================

@pytest.fixture
async def dashboard_test_user(clean_database):
    """Create a test user for dashboard tests"""
    from melting.core.auth.auth_manager import auth_manager

    user = await auth_manager.register_user(
        username="dashboarduser",
        email="dashboard@test.com",
        password="TestPass123!"
    )
    return user


@pytest.fixture
async def dashboard_test_user_with_data(dashboard_test_user):
    """Create user with companies, jobs linked via user_companies and user_jobs tables"""
    user_id = str(dashboard_test_user.id)

    # Create companies
    company1 = await companies_dao.create({"name": "Company One", "website": "https://one.com"})
    company2 = await companies_dao.create({"name": "Company Two", "website": "https://two.com"})

    # Link companies to user via user_companies table with different statuses
    await test_setup_dao.link_user_company(user_id, str(company1.id), "researching")
    await test_setup_dao.link_user_company(user_id, str(company2.id), "applied")

    # Create jobs
    job1 = await jobs_dao.create({
        "company_id": str(company1.id),
        "title": "Engineer",
        "application_url": "https://one.com/jobs/1"
    })
    job2 = await jobs_dao.create({
        "company_id": str(company2.id),
        "title": "Manager",
        "application_url": "https://two.com/jobs/1"
    })

    # Link jobs to user via user_jobs table with different statuses
    await test_setup_dao.link_user_job(user_id, str(job1.id), "saved")
    await test_setup_dao.link_user_job(user_id, str(job2.id), "applied")

    return {
        "user_id": user_id,
        "company_ids": [str(company1.id), str(company2.id)],
        "job_ids": [str(job1.id), str(job2.id)]
    }


# =============================================================================
# Company Status Tests
# =============================================================================

@pytest.mark.asyncio
async def test_get_companies_by_status(dashboard_test_user_with_data):
    """Test company status aggregation returns correct counts per status"""
    # Arrange
    user_id = dashboard_test_user_with_data["user_id"]

    # Act
    result = await pipeline_dao.get_companies_by_status(user_id)

    # Assert - fixture creates 2 companies: one "researching", one "applied"
    assert isinstance(result, dict)
    assert result["researching"] == 1
    assert result["applied"] == 1
    assert sum(result.values()) == 2  # Total matches fixture setup


@pytest.mark.asyncio
async def test_get_companies_by_status_empty(dashboard_test_user):
    """Test empty dict when user has no tracked companies"""
    # Arrange
    user_id = str(dashboard_test_user.id)

    # Act
    result = await pipeline_dao.get_companies_by_status(user_id)

    # Assert
    assert result == {}


@pytest.mark.asyncio
async def test_get_companies_by_status_returns_dict_with_int_values(dashboard_test_user_with_data):
    """Test return type is Dict[str, int] as documented"""
    # Arrange
    user_id = dashboard_test_user_with_data["user_id"]

    # Act
    result = await pipeline_dao.get_companies_by_status(user_id)

    # Assert - verify types match Dict[str, int]
    for status, count in result.items():
        assert isinstance(status, str), f"Status key should be str, got {type(status)}"
        assert isinstance(count, int), f"Count value should be int, got {type(count)}"
        assert count > 0, "Counts should be positive integers"


# =============================================================================
# Job Status Tests
# =============================================================================

@pytest.mark.asyncio
async def test_get_jobs_by_status(dashboard_test_user_with_data):
    """Test job status aggregation returns correct counts per status"""
    # Arrange
    user_id = dashboard_test_user_with_data["user_id"]

    # Act
    result = await pipeline_dao.get_jobs_by_status(user_id)

    # Assert - fixture creates 2 jobs: one "saved", one "applied"
    assert isinstance(result, dict)
    assert result["saved"] == 1
    assert result["applied"] == 1
    assert sum(result.values()) == 2  # Total matches fixture setup


@pytest.mark.asyncio
async def test_get_jobs_by_status_empty(dashboard_test_user):
    """Test empty dict when user has no tracked jobs"""
    # Arrange
    user_id = str(dashboard_test_user.id)

    # Act
    result = await pipeline_dao.get_jobs_by_status(user_id)

    # Assert
    assert result == {}


@pytest.mark.asyncio
async def test_get_jobs_by_status_returns_dict_with_int_values(dashboard_test_user_with_data):
    """Test return type is Dict[str, int] as documented"""
    # Arrange
    user_id = dashboard_test_user_with_data["user_id"]

    # Act
    result = await pipeline_dao.get_jobs_by_status(user_id)

    # Assert - verify types match Dict[str, int]
    for status, count in result.items():
        assert isinstance(status, str), f"Status key should be str, got {type(status)}"
        assert isinstance(count, int), f"Count value should be int, got {type(count)}"


# =============================================================================
# Contact Status Tests
# =============================================================================

@pytest.mark.asyncio
async def test_get_contacts_by_status(dashboard_test_user_with_data):
    """Test contact status aggregation returns correct structure"""
    # Arrange
    user_id = dashboard_test_user_with_data["user_id"]

    # Act
    result = await pipeline_dao.get_contacts_by_status(user_id)

    # Assert - fixture doesn't create contacts, so empty dict expected
    # If contacts were added to fixture, assert specific counts here
    assert isinstance(result, dict)


@pytest.mark.asyncio
async def test_get_contacts_by_status_empty(dashboard_test_user):
    """Test empty dict when user has no tracked contacts"""
    # Arrange
    user_id = str(dashboard_test_user.id)

    # Act
    result = await pipeline_dao.get_contacts_by_status(user_id)

    # Assert
    assert result == {}


@pytest.mark.asyncio
async def test_get_contacts_by_status_with_data(dashboard_test_user):
    """Test contact status aggregation with actual contact data"""
    # Arrange
    user_id = str(dashboard_test_user.id)

    # Create a company first (contacts need company_id for sequences)
    company = await companies_dao.create({"name": "Test Company", "website": "https://test.com"})

    # Create a contact
    contact = await contacts_dao.create_contact({
        "first_name": "Test",
        "last_name": "Contact",
        "email": "test@example.com",
        "company_id": str(company.id)
    })

    # Enroll contact in a sequence
    await test_setup_dao.create_sequence_and_enroll(user_id, str(company.id), str(contact["id"]), "active")

    # Act
    result = await pipeline_dao.get_contacts_by_status(user_id)

    # Assert - contact is in sequence with 'active' status
    assert result["active"] == 1
    assert sum(result.values()) == 1


# =============================================================================
# Messages Status Tests
# =============================================================================

@pytest.mark.asyncio
async def test_get_messages_by_status_empty(dashboard_test_user):
    """Test empty dict when user has no messages"""
    # Arrange
    user_id = str(dashboard_test_user.id)

    # Act
    result = await pipeline_dao.get_messages_by_status(user_id)

    # Assert
    assert result == {}


# =============================================================================
# Activity Feed Tests
# =============================================================================

@pytest.mark.asyncio
async def test_get_recent_activity(dashboard_test_user_with_data):
    """Test activity feed returns activities with all required fields"""
    # Arrange
    user_id = dashboard_test_user_with_data["user_id"]

    # Act
    result = await pipeline_dao.get_recent_activity(user_id, limit=10)

    # Assert - should have activities from companies and jobs created in fixture
    assert isinstance(result, list)
    assert len(result) >= 2  # At least 2 companies + 2 jobs from fixture

    # Verify each activity has all required fields with correct types
    for activity in result:
        assert "activity_type" in activity
        assert "timestamp" in activity
        assert "entity_id" in activity
        assert "entity_name" in activity
        assert "status" in activity

        # Verify activity_type is one of expected values
        valid_types = {"company_tracked", "job_tracked", "contact_enrolled", "message_sent", "message_received"}
        assert activity["activity_type"] in valid_types, f"Unexpected activity type: {activity['activity_type']}"

        # Verify entity_id is a string (UUID converted to str)
        assert isinstance(activity["entity_id"], str)

        # Verify timestamp is ISO format string or None
        if activity["timestamp"] is not None:
            assert isinstance(activity["timestamp"], str)
            # Should be parseable as ISO datetime
            datetime.fromisoformat(activity["timestamp"])


@pytest.mark.asyncio
async def test_get_recent_activity_respects_limit(dashboard_test_user_with_data):
    """Test activity feed respects limit parameter"""
    # Arrange
    user_id = dashboard_test_user_with_data["user_id"]

    # Act
    result = await pipeline_dao.get_recent_activity(user_id, limit=2)

    # Assert
    assert len(result) <= 2


@pytest.mark.asyncio
async def test_get_recent_activity_ordered_by_timestamp(dashboard_test_user_with_data):
    """Test activity feed is ordered by timestamp descending (most recent first)"""
    # Arrange
    user_id = dashboard_test_user_with_data["user_id"]

    # Act
    result = await pipeline_dao.get_recent_activity(user_id, limit=10)

    # Assert - verify descending order
    if len(result) >= 2:
        timestamps = [
            datetime.fromisoformat(a["timestamp"])
            for a in result
            if a["timestamp"] is not None
        ]
        for i in range(len(timestamps) - 1):
            assert timestamps[i] >= timestamps[i + 1], "Activities should be ordered by timestamp DESC"


@pytest.mark.asyncio
async def test_get_recent_activity_empty(dashboard_test_user):
    """Test empty list when no activities exist"""
    # Arrange
    user_id = str(dashboard_test_user.id)

    # Act
    result = await pipeline_dao.get_recent_activity(user_id)

    # Assert
    assert result == []


@pytest.mark.asyncio
async def test_get_recent_activity_default_limit(dashboard_test_user_with_data):
    """Test activity feed uses default limit of 10"""
    # Arrange
    user_id = dashboard_test_user_with_data["user_id"]

    # Act - call without limit parameter
    result = await pipeline_dao.get_recent_activity(user_id)

    # Assert - should not exceed default limit
    assert len(result) <= 10
