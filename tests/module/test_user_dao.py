"""Module tests for UsersDAO"""
import pytest
from datetime import datetime, timedelta
from melting.core.dao import users_dao
from melting.core.dao.models import User
from melting.core.auth.auth_utils import generate_password_hash, hash_reset_token


@pytest.mark.asyncio
async def test_create_user(clean_database):
    """Test creating a new user"""
    user = await users_dao.create({
        "username": "moduleuser",
        "email": "module@example.com",
        "password_hash": generate_password_hash("TestPass123!"),
        "is_active": True
    })

    assert isinstance(user, User)
    assert user.username == "moduleuser"
    assert user.email == "module@example.com"
    assert isinstance(user.id, str)  # UUID converted to string


@pytest.mark.asyncio
async def test_get_by_username(test_user):
    """Test retrieving user by username"""
    user = await users_dao.get_by_username("testuser")

    assert user is not None
    assert isinstance(user, User)
    assert user.username == "testuser"
    assert user.email == "test@example.com"


@pytest.mark.asyncio
async def test_get_by_id(test_user):
    """Test retrieving user by ID"""
    user = await users_dao.get_by_id(test_user.id)

    assert user is not None
    assert user.id == test_user.id
    assert user.username == "testuser"


# ===========================================
# Password Reset Token Tests
# ===========================================

@pytest.mark.asyncio
async def test_store_password_reset_token(clean_database):
    """Test storing a password reset token"""
    # Create a user first
    user = await users_dao.create({
        "username": "resetuser",
        "email": "reset@example.com",
        "password_hash": generate_password_hash("TestPass123!"),
    })

    # Store a reset token
    token = "test-reset-token-12345"
    token_hash = hash_reset_token(token)
    expires_at = datetime.now() + timedelta(hours=1)

    await users_dao.store_password_reset_token(
        user_id=user.id,
        token_hash=token_hash,
        expires_at=expires_at
    )

    # Verify token was stored by looking up user
    found_user = await users_dao.get_by_reset_token_hash(token_hash)
    assert found_user is not None
    assert found_user.id == user.id
    assert found_user.password_reset_token_expires_at is not None


@pytest.mark.asyncio
async def test_get_by_reset_token_hash_not_found(clean_database):
    """Test looking up user by non-existent token hash returns None"""
    fake_token_hash = hash_reset_token("nonexistent-token")
    user = await users_dao.get_by_reset_token_hash(fake_token_hash)
    assert user is None


@pytest.mark.asyncio
async def test_clear_password_reset_token(clean_database):
    """Test clearing a password reset token after use"""
    # Create a user with a token
    user = await users_dao.create({
        "username": "clearuser",
        "email": "clear@example.com",
        "password_hash": generate_password_hash("TestPass123!"),
    })

    token = "test-token-to-clear"
    token_hash = hash_reset_token(token)
    expires_at = datetime.now() + timedelta(hours=1)

    await users_dao.store_password_reset_token(
        user_id=user.id,
        token_hash=token_hash,
        expires_at=expires_at
    )

    # Verify token exists
    found_user = await users_dao.get_by_reset_token_hash(token_hash)
    assert found_user is not None

    # Clear the token
    await users_dao.clear_password_reset_token(user.id)

    # Verify token is cleared (lookup should return None)
    found_user = await users_dao.get_by_reset_token_hash(token_hash)
    assert found_user is None


@pytest.mark.asyncio
async def test_password_reset_token_replacement(clean_database):
    """Test that storing a new token replaces the old one"""
    # Create a user
    user = await users_dao.create({
        "username": "replaceuser",
        "email": "replace@example.com",
        "password_hash": generate_password_hash("TestPass123!"),
    })

    # Store first token
    token1 = "first-token"
    token1_hash = hash_reset_token(token1)
    expires_at = datetime.now() + timedelta(hours=1)

    await users_dao.store_password_reset_token(
        user_id=user.id,
        token_hash=token1_hash,
        expires_at=expires_at
    )

    # Verify first token works
    found_user = await users_dao.get_by_reset_token_hash(token1_hash)
    assert found_user is not None

    # Store second token (should replace first)
    token2 = "second-token"
    token2_hash = hash_reset_token(token2)

    await users_dao.store_password_reset_token(
        user_id=user.id,
        token_hash=token2_hash,
        expires_at=expires_at
    )

    # First token should no longer work
    found_user = await users_dao.get_by_reset_token_hash(token1_hash)
    assert found_user is None

    # Second token should work
    found_user = await users_dao.get_by_reset_token_hash(token2_hash)
    assert found_user is not None
    assert found_user.id == user.id


# Note: username_exists and email_exists methods not yet implemented in DAO


# ===========================================
# Job Enrichment Tracking Tests
# ===========================================

@pytest.mark.asyncio
async def test_increment_jobs_enriched(clean_database):
    """Test incrementing the jobs_enriched counter"""
    # Create a user
    user = await users_dao.create({
        "username": "enrichuser",
        "email": "enrich@example.com",
        "password_hash": generate_password_hash("TestPass123!"),
        "is_active": True
    })

    # Initial count should be 0
    assert user.jobs_enriched == 0

    # Increment once
    new_count = await users_dao.increment_jobs_enriched(user.id)
    assert new_count == 1

    # Increment again
    new_count = await users_dao.increment_jobs_enriched(user.id)
    assert new_count == 2

    # Verify via get
    updated_user = await users_dao.get_by_id(user.id)
    assert updated_user.jobs_enriched == 2
