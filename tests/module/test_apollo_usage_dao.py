"""Module tests for ApolloUsageDAO"""
import pytest
from datetime import datetime
from melting.core.dao.apollo_usage_dao import apollo_usage_dao
from melting.core.dao.users_dao import users_dao


@pytest.mark.asyncio
async def test_record_usage(clean_database):
    """Test recording Apollo API usage"""
    # Create a user first
    user_data = {
        "username": "testuser",
        "email": "test@example.com",
        "password_hash": "hashed_password",
        "first_name": "Test",
        "last_name": "User"
    }
    user = await users_dao.create(user_data)

    # Record usage
    usage_data = {
        "operation_type": "enrich_organization",
        "credits_used": 1,
        "user_id": user.id,
        "resource_type": "company",
        "resource_id": user.id,  # Using user.id as placeholder UUID
        "request_metadata": {"domain": "example.com"}
    }

    await apollo_usage_dao.record_usage(usage_data)

    # Verify by fetching recent usage
    recent = await apollo_usage_dao.get_recent_usage(limit=1)
    assert len(recent) == 1
    assert recent[0]["operation_type"] == "enrich_organization"
    assert recent[0]["credits_used"] == 1
    assert recent[0]["username"] == "testuser"


@pytest.mark.asyncio
async def test_get_monthly_usage(clean_database):
    """Test getting total monthly usage"""
    # Create user
    user_data = {
        "username": "testuser",
        "email": "test@example.com",
        "password_hash": "hashed_password",
        "first_name": "Test",
        "last_name": "User"
    }
    user = await users_dao.create(user_data)

    current_month = datetime.now().strftime("%Y-%m")

    # Initially should be zero
    usage = await apollo_usage_dao.get_monthly_usage(current_month)
    assert usage["credits_used"] == 0
    assert usage["request_count"] == 0
    assert usage["month"] == current_month

    # Record some usage
    await apollo_usage_dao.record_usage({
        "operation_type": "enrich_organization",
        "credits_used": 5,
        "user_id": user.id
    })

    await apollo_usage_dao.record_usage({
        "operation_type": "enrich_person",
        "credits_used": 3,
        "user_id": user.id
    })

    # Check updated usage
    usage = await apollo_usage_dao.get_monthly_usage(current_month)
    assert usage["credits_used"] == 8
    assert usage["request_count"] == 2


@pytest.mark.asyncio
async def test_get_user_monthly_usage(clean_database):
    """Test getting per-user monthly usage"""
    # Create two users
    user1_data = {
        "username": "user1",
        "email": "user1@example.com",
        "password_hash": "hashed_password",
        "first_name": "User",
        "last_name": "One"
    }
    user1 = await users_dao.create(user1_data)

    user2_data = {
        "username": "user2",
        "email": "user2@example.com",
        "password_hash": "hashed_password",
        "first_name": "User",
        "last_name": "Two"
    }
    user2 = await users_dao.create(user2_data)

    current_month = datetime.now().strftime("%Y-%m")

    # Record usage for user1
    await apollo_usage_dao.record_usage({
        "operation_type": "enrich_organization",
        "credits_used": 5,
        "user_id": user1.id
    })

    # Record usage for user2
    await apollo_usage_dao.record_usage({
        "operation_type": "enrich_person",
        "credits_used": 3,
        "user_id": user2.id
    })

    # Check user1 usage
    user1_usage = await apollo_usage_dao.get_user_monthly_usage(user1.id, current_month)
    assert user1_usage["credits_used"] == 5
    assert user1_usage["request_count"] == 1
    assert user1_usage["user_id"] == user1.id

    # Check user2 usage
    user2_usage = await apollo_usage_dao.get_user_monthly_usage(user2.id, current_month)
    assert user2_usage["credits_used"] == 3
    assert user2_usage["request_count"] == 1
    assert user2_usage["user_id"] == user2.id


@pytest.mark.asyncio
async def test_get_usage_by_user(clean_database):
    """Test getting usage breakdown by user"""
    # Create two users
    user1_data = {
        "username": "user1",
        "email": "user1@example.com",
        "password_hash": "hashed_password",
        "first_name": "User",
        "last_name": "One"
    }
    user1 = await users_dao.create(user1_data)

    user2_data = {
        "username": "user2",
        "email": "user2@example.com",
        "password_hash": "hashed_password",
        "first_name": "User",
        "last_name": "Two"
    }
    user2 = await users_dao.create(user2_data)

    current_month = datetime.now().strftime("%Y-%m")

    # Record usage for both users
    await apollo_usage_dao.record_usage({
        "operation_type": "enrich_organization",
        "credits_used": 10,
        "user_id": user1.id
    })

    await apollo_usage_dao.record_usage({
        "operation_type": "enrich_person",
        "credits_used": 5,
        "user_id": user2.id
    })

    await apollo_usage_dao.record_usage({
        "operation_type": "enrich_organization",
        "credits_used": 2,
        "user_id": user1.id
    })

    # Get breakdown
    breakdown = await apollo_usage_dao.get_usage_by_user(current_month)

    assert len(breakdown) == 2

    # Should be sorted by credits_used DESC (user1 has 12, user2 has 5)
    assert breakdown[0]["username"] == "user1"
    assert breakdown[0]["credits_used"] == 12
    assert breakdown[0]["request_count"] == 2

    assert breakdown[1]["username"] == "user2"
    assert breakdown[1]["credits_used"] == 5
    assert breakdown[1]["request_count"] == 1


@pytest.mark.asyncio
async def test_get_usage_by_operation(clean_database):
    """Test getting usage breakdown by operation type"""
    # Create user
    user_data = {
        "username": "testuser",
        "email": "test@example.com",
        "password_hash": "hashed_password",
        "first_name": "Test",
        "last_name": "User"
    }
    user = await users_dao.create(user_data)

    current_month = datetime.now().strftime("%Y-%m")

    # Record different operations
    await apollo_usage_dao.record_usage({
        "operation_type": "enrich_organization",
        "credits_used": 1,
        "user_id": user.id
    })

    await apollo_usage_dao.record_usage({
        "operation_type": "enrich_organization",
        "credits_used": 1,
        "user_id": user.id
    })

    await apollo_usage_dao.record_usage({
        "operation_type": "enrich_person",
        "credits_used": 1,
        "user_id": user.id
    })

    await apollo_usage_dao.record_usage({
        "operation_type": "get_job_postings",
        "credits_used": 1,
        "user_id": user.id
    })

    # Get breakdown
    breakdown = await apollo_usage_dao.get_usage_by_operation(current_month)

    assert len(breakdown) == 3

    # Find each operation type
    enrich_org = next((op for op in breakdown if op["operation_type"] == "enrich_organization"), None)
    enrich_person = next((op for op in breakdown if op["operation_type"] == "enrich_person"), None)
    get_jobs = next((op for op in breakdown if op["operation_type"] == "get_job_postings"), None)

    assert enrich_org is not None
    assert enrich_org["credits_used"] == 2
    assert enrich_org["request_count"] == 2

    assert enrich_person is not None
    assert enrich_person["credits_used"] == 1
    assert enrich_person["request_count"] == 1

    assert get_jobs is not None
    assert get_jobs["credits_used"] == 1
    assert get_jobs["request_count"] == 1


@pytest.mark.asyncio
async def test_get_recent_usage(clean_database):
    """Test getting recent usage records"""
    # Create user
    user_data = {
        "username": "testuser",
        "email": "test@example.com",
        "password_hash": "hashed_password",
        "first_name": "Test",
        "last_name": "User"
    }
    user = await users_dao.create(user_data)

    # Record multiple usage records
    for i in range(5):
        await apollo_usage_dao.record_usage({
            "operation_type": f"operation_{i}",
            "credits_used": i + 1,
            "user_id": user.id,
            "resource_type": "company",
            "request_metadata": {"test": f"value_{i}"}
        })

    # Get recent usage with limit
    recent = await apollo_usage_dao.get_recent_usage(limit=3)

    assert len(recent) == 3

    # Should be sorted by created_at DESC (most recent first)
    assert recent[0]["operation_type"] == "operation_4"
    assert recent[0]["credits_used"] == 5
    assert recent[0]["username"] == "testuser"
    assert recent[0]["request_metadata"]["test"] == "value_4"

    assert recent[1]["operation_type"] == "operation_3"
    assert recent[2]["operation_type"] == "operation_2"

    # Test getting all records
    all_recent = await apollo_usage_dao.get_recent_usage(limit=100)
    assert len(all_recent) == 5


@pytest.mark.asyncio
async def test_record_usage_without_optional_fields(clean_database):
    """Test recording usage without optional fields"""
    # Create user
    user_data = {
        "username": "testuser",
        "email": "test@example.com",
        "password_hash": "hashed_password",
        "first_name": "Test",
        "last_name": "User"
    }
    user = await users_dao.create(user_data)

    # Record minimal usage data
    minimal_data = {
        "operation_type": "test_operation",
        "credits_used": 1,
        "user_id": user.id
    }

    await apollo_usage_dao.record_usage(minimal_data)

    # Verify it was recorded
    recent = await apollo_usage_dao.get_recent_usage(limit=1)
    assert len(recent) == 1
    assert recent[0]["operation_type"] == "test_operation"
    assert recent[0]["resource_type"] is None
    assert recent[0]["resource_id"] is None
    assert recent[0]["request_metadata"] == {}


@pytest.mark.asyncio
async def test_monthly_usage_different_months(clean_database):
    """Test that monthly usage is correctly scoped to the month"""
    # Create user
    user_data = {
        "username": "testuser",
        "email": "test@example.com",
        "password_hash": "hashed_password",
        "first_name": "Test",
        "last_name": "User"
    }
    user = await users_dao.create(user_data)

    current_month = datetime.now().strftime("%Y-%m")

    # Record usage in current month
    await apollo_usage_dao.record_usage({
        "operation_type": "enrich_organization",
        "credits_used": 5,
        "user_id": user.id
    })

    # Check current month
    current_usage = await apollo_usage_dao.get_monthly_usage(current_month)
    assert current_usage["credits_used"] == 5

    # Check different month (should be zero)
    different_month = "2020-01"
    different_usage = await apollo_usage_dao.get_monthly_usage(different_month)
    assert different_usage["credits_used"] == 0
    assert different_usage["request_count"] == 0
