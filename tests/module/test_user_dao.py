"""Module tests for UsersDAO"""
import pytest
from melting.core.dao import users_dao
from melting.core.dao.models import User
from melting.core.auth.auth_utils import generate_password_hash


@pytest.mark.asyncio
async def test_create_user(clean_database):
    """Test creating a new user"""
    user = await users_dao.create({
        "username": "moduleuser",
        "email": "module@example.com",
        "password_hash": generate_password_hash("testpass123"),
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


# Note: username_exists and email_exists methods not yet implemented in DAO
