"""Module tests for UsersDAO"""
import pytest
from melting.core.dao.system.users_dao import users_dao
from melting.core.dao.models import User


@pytest.mark.asyncio
async def test_create_user(clean_database):
    """Test creating a new user"""
    user = await users_dao.create({
        "username": "newuser",
        "email": "new@example.com",
        "password_hash": "hashed_password",
        "is_active": True
    })

    assert isinstance(user, User)
    assert user.username == "newuser"
    assert user.email == "new@example.com"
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


# Note: username_exists and email_exists methods not yet implemented in DAO
