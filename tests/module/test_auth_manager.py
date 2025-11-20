"""Module tests for AuthManager"""
import pytest
from datetime import datetime
from unittest.mock import AsyncMock, patch
from melting.core.auth.auth_manager import auth_manager
from melting.core.auth.auth_utils import generate_password_hash
from melting.core.dao.models import User
from melting.core.exceptions import ValidationException, AuthenticationException


@pytest.mark.asyncio
async def test_register_user():
    """Test user registration"""
    # Mock user that will be created
    mock_user = User(
        id="test-user-id",
        username="newuser",
        email="new@example.com",
        password_hash=generate_password_hash("securepass123"),
        is_active=True,
        created_at=datetime.now(),
        updated_at=datetime.now()
    )

    with patch('melting.core.dao.users_dao') as mock_dao:
        # Setup mocks - no existing user
        mock_dao.get_by_username = AsyncMock(return_value=None)
        mock_dao.get_by_email = AsyncMock(return_value=None)
        mock_dao.create = AsyncMock(return_value=mock_user)

        # Call manager
        user = await auth_manager.register_user(
            username="newuser",
            email="new@example.com",
            password="securepass123"
        )

        # Assertions
        assert user.username == "newuser"
        assert user.email == "new@example.com"
        assert user.is_active is True

        # Verify DAO was called
        mock_dao.get_by_username.assert_called_once_with("newuser")
        mock_dao.get_by_email.assert_called_once_with("new@example.com")
        mock_dao.create.assert_called_once()


@pytest.mark.asyncio
async def test_register_duplicate_username():
    """Test registration with duplicate username fails"""
    # Mock existing user
    existing_user = User(
        id="existing-user-id",
        username="testuser",
        email="test@example.com",
        password_hash=generate_password_hash("testpass123"),
        is_active=True,
        created_at=datetime.now(),
        updated_at=datetime.now()
    )

    with patch('melting.core.dao.users_dao') as mock_dao:
        # Mock get_by_username to return existing user
        mock_dao.get_by_username = AsyncMock(return_value=existing_user)

        with pytest.raises(ValidationException, match="Username already exists"):
            await auth_manager.register_user(
                username="testuser",
                email="different@example.com",
                password="password123"
            )

        # Verify DAO was called
        mock_dao.get_by_username.assert_called_once_with("testuser")
        # create should NOT be called
        mock_dao.create.assert_not_called()


@pytest.mark.asyncio
async def test_register_weak_password():
    """Test registration with weak password fails"""
    # No mocks needed - validation happens before DAO access
    with pytest.raises(ValidationException, match="at least 8 characters"):
        await auth_manager.register_user(
            username="newuser",
            email="new@example.com",
            password="weak"
        )


@pytest.mark.asyncio
async def test_login_success():
    """Test successful login"""
    # Mock user with REAL bcrypt hash for "testpass123"
    mock_user = User(
        id="test-user-id",
        username="testuser",
        email="test@example.com",
        password_hash=generate_password_hash("testpass123"),
        is_active=True,
        created_at=datetime.now(),
        updated_at=datetime.now()
    )

    with patch('melting.core.dao.users_dao') as mock_dao:
        mock_dao.get_by_username = AsyncMock(return_value=mock_user)
        mock_dao.update_last_login = AsyncMock()

        result = await auth_manager.login_user(
            username="testuser",
            password="testpass123"
        )

        assert result is not None
        assert "token" in result
        assert result["user_id"] == "test-user-id"
        assert result["username"] == "testuser"
        assert isinstance(result["token"], str)

        # Verify DAO was called
        mock_dao.get_by_username.assert_called_once_with("testuser")


@pytest.mark.asyncio
async def test_login_wrong_password():
    """Test login with wrong password fails"""
    # Mock user with REAL bcrypt hash for "testpass123"
    mock_user = User(
        id="test-user-id",
        username="testuser",
        email="test@example.com",
        password_hash=generate_password_hash("testpass123"),
        is_active=True,
        created_at=datetime.now(),
        updated_at=datetime.now()
    )

    with patch('melting.core.dao.users_dao') as mock_dao:
        mock_dao.get_by_username = AsyncMock(return_value=mock_user)
        mock_dao.update_failed_login = AsyncMock()  # Mock failed login tracking

        result = await auth_manager.login_user(
            username="testuser",
            password="wrongpassword"
        )

        # login_user returns None on failure
        assert result is None

        # Verify DAO was called
        mock_dao.get_by_username.assert_called_once_with("testuser")
        # Verify failed login was tracked
        mock_dao.update_failed_login.assert_called_once()


@pytest.mark.asyncio
async def test_login_nonexistent_user():
    """Test login with nonexistent user fails"""
    with patch('melting.core.dao.users_dao') as mock_dao:
        # Mock get_by_username to return None (user not found)
        mock_dao.get_by_username = AsyncMock(return_value=None)

        result = await auth_manager.login_user(
            username="nonexistent",
            password="password123"
        )

        # login_user returns None on failure
        assert result is None

        # Verify DAO was called
        mock_dao.get_by_username.assert_called_once_with("nonexistent")
