"""Module tests for AuthManager"""
import pytest
from melting.core.auth.auth_manager import auth_manager
from melting.core.exceptions import ValidationException, AuthenticationException


@pytest.mark.asyncio
async def test_register_user(clean_database):
    """Test user registration"""
    user = await auth_manager.register_user(
        username="newuser",
        email="new@example.com",
        password="securepass123"
    )

    assert user.username == "newuser"
    assert user.email == "new@example.com"
    assert user.is_active is True


@pytest.mark.asyncio
async def test_register_duplicate_username(test_user):
    """Test registration with duplicate username fails"""
    with pytest.raises(ValidationException, match="Username already exists"):
        await auth_manager.register_user(
            username="testuser",
            email="different@example.com",
            password="password123"
        )


@pytest.mark.asyncio
async def test_register_weak_password(clean_database):
    """Test registration with weak password fails"""
    with pytest.raises(ValidationException, match="at least 8 characters"):
        await auth_manager.register_user(
            username="newuser",
            email="new@example.com",
            password="weak"
        )


async def test_login_success(test_user):
    """Test successful login"""
    result = await auth_manager.login_user(
        username="testuser",
        password="testpass123"
    )

    assert result is not None
    assert "token" in result
    assert result["user_id"] == test_user.id
    assert result["username"] == "testuser"
    assert isinstance(result["token"], str)


async def test_login_wrong_password(test_user):
    """Test login with wrong password fails"""
    result = await auth_manager.login_user(
        username="testuser",
        password="wrongpassword"
    )

    # login_user returns None on failure, doesn't raise exception
    assert result is None


async def test_login_nonexistent_user(clean_database):
    """Test login with nonexistent user fails"""
    result = await auth_manager.login_user(
        username="nonexistent",
        password="password123"
    )

    # login_user returns None on failure, doesn't raise exception
    assert result is None
