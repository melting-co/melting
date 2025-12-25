"""Module tests for AuthManager"""
import pytest
from datetime import datetime, timedelta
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
        password_hash=generate_password_hash("SecurePass123!"),
        is_active=True,
        created_at=datetime.now(),
        updated_at=datetime.now()
    )

    with patch('melting.core.dao.users_dao') as mock_dao:
        # Setup mocks - no existing user
        mock_dao.get_by_username = AsyncMock(return_value=None)
        mock_dao.get_by_email = AsyncMock(return_value=None)
        mock_dao.create = AsyncMock(return_value=mock_user)

        # Call manager - password must meet strength requirements:
        # 12+ chars, uppercase, lowercase, digit, special char
        user = await auth_manager.register_user(
            username="newuser",
            email="new@example.com",
            password="SecurePass123!"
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
        password_hash=generate_password_hash("TestPass123!"),
        is_active=True,
        created_at=datetime.now(),
        updated_at=datetime.now()
    )

    with patch('melting.core.dao.users_dao') as mock_dao:
        # Mock get_by_username to return existing user
        mock_dao.get_by_username = AsyncMock(return_value=existing_user)

        # Password must meet strength requirements to get past validation
        with pytest.raises(ValidationException, match="Username already exists"):
            await auth_manager.register_user(
                username="testuser",
                email="different@example.com",
                password="ValidPassword1!"
            )

        # Verify DAO was called
        mock_dao.get_by_username.assert_called_once_with("testuser")
        # create should NOT be called
        mock_dao.create.assert_not_called()


@pytest.mark.asyncio
async def test_register_weak_password():
    """Test registration with weak password fails - must be at least 12 characters"""
    # No mocks needed - validation happens before DAO access
    with pytest.raises(ValidationException, match="at least 12 characters"):
        await auth_manager.register_user(
            username="newuser",
            email="new@example.com",
            password="weak"
        )


@pytest.mark.asyncio
async def test_register_password_missing_uppercase():
    """Test registration fails when password is missing uppercase"""
    with pytest.raises(ValidationException, match="uppercase"):
        await auth_manager.register_user(
            username="newuser",
            email="new@example.com",
            password="alllowercase123!"
        )


@pytest.mark.asyncio
async def test_register_password_missing_special_char():
    """Test registration fails when password is missing special character"""
    with pytest.raises(ValidationException, match="special character"):
        await auth_manager.register_user(
            username="newuser",
            email="new@example.com",
            password="NoSpecialChar123"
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
        # Mock get_by_email to return None (also not found by email)
        mock_dao.get_by_email = AsyncMock(return_value=None)

        result = await auth_manager.login_user(
            username="nonexistent",
            password="password123"
        )

        # login_user returns None on failure
        assert result is None

        # Verify DAO was called - tries username first, then email
        mock_dao.get_by_username.assert_called_once_with("nonexistent")
        mock_dao.get_by_email.assert_called_once_with("nonexistent")


# ===========================================
# Password Reset Tests
# ===========================================

@pytest.mark.asyncio
async def test_request_password_reset_existing_user():
    """Test password reset request for existing user"""
    mock_user = User(
        id="test-user-id",
        username="testuser",
        email="test@example.com",
        password_hash=generate_password_hash("OldPassword123!"),
        is_active=True,
        created_at=datetime.now(),
        updated_at=datetime.now()
    )

    with patch('melting.core.dao.users_dao') as mock_dao, \
         patch.object(auth_manager, '_send_password_reset_email', new_callable=AsyncMock) as mock_send:
        mock_dao.get_by_email = AsyncMock(return_value=mock_user)
        mock_dao.store_password_reset_token = AsyncMock()

        result = await auth_manager.request_password_reset("test@example.com")

        # Should always return success (security - don't reveal if email exists)
        assert result["status"] == "success"
        assert "If an account exists" in result["message"]

        # Verify DAO was called to store token
        mock_dao.get_by_email.assert_called_once_with("test@example.com")
        mock_dao.store_password_reset_token.assert_called_once()

        # Verify email was sent
        mock_send.assert_called_once()


@pytest.mark.asyncio
async def test_request_password_reset_nonexistent_user():
    """Test password reset request for non-existent user still returns success"""
    with patch('melting.core.dao.users_dao') as mock_dao:
        mock_dao.get_by_email = AsyncMock(return_value=None)

        result = await auth_manager.request_password_reset("nonexistent@example.com")

        # Should still return success (security - don't reveal if email exists)
        assert result["status"] == "success"
        assert "If an account exists" in result["message"]

        # Verify we looked up the email but didn't store any token
        mock_dao.get_by_email.assert_called_once_with("nonexistent@example.com")
        mock_dao.store_password_reset_token.assert_not_called()


@pytest.mark.asyncio
async def test_request_password_reset_inactive_user():
    """Test password reset request for inactive user returns success but doesn't send email"""
    mock_user = User(
        id="test-user-id",
        username="testuser",
        email="test@example.com",
        password_hash=generate_password_hash("OldPassword123!"),
        is_active=False,  # Inactive user
        created_at=datetime.now(),
        updated_at=datetime.now()
    )

    with patch('melting.core.dao.users_dao') as mock_dao:
        mock_dao.get_by_email = AsyncMock(return_value=mock_user)

        result = await auth_manager.request_password_reset("test@example.com")

        # Should return success (don't reveal user status)
        assert result["status"] == "success"

        # Should not store token for inactive user
        mock_dao.store_password_reset_token.assert_not_called()


@pytest.mark.asyncio
async def test_reset_password_valid_token():
    """Test password reset with valid token"""
    from datetime import timezone
    from melting.core.auth.auth_utils import hash_reset_token

    token = "valid-reset-token-12345"
    token_hash = hash_reset_token(token)
    # Use timezone-aware datetime to avoid timezone comparison issues
    expires_at = datetime.now(timezone.utc) + timedelta(hours=1)  # Not expired

    mock_user = User(
        id="test-user-id",
        username="testuser",
        email="test@example.com",
        password_hash=generate_password_hash("OldPassword123!"),
        is_active=True,
        password_reset_token_expires_at=expires_at,
        created_at=datetime.now(timezone.utc),
        updated_at=datetime.now(timezone.utc)
    )

    with patch('melting.core.dao.users_dao') as mock_dao:
        mock_dao.get_by_reset_token_hash = AsyncMock(return_value=mock_user)
        mock_dao.update_password = AsyncMock()
        mock_dao.clear_password_reset_token = AsyncMock()

        result = await auth_manager.reset_password(
            token=token,
            new_password="NewSecurePass123!"
        )

        assert result["status"] == "success"
        assert "successfully" in result["message"].lower()

        # Verify password was updated and token was cleared
        mock_dao.get_by_reset_token_hash.assert_called_once_with(token_hash)
        mock_dao.update_password.assert_called_once()
        mock_dao.clear_password_reset_token.assert_called_once_with("test-user-id")


@pytest.mark.asyncio
async def test_reset_password_invalid_token():
    """Test password reset with invalid token fails"""
    with patch('melting.core.dao.users_dao') as mock_dao:
        mock_dao.get_by_reset_token_hash = AsyncMock(return_value=None)

        with pytest.raises(ValidationException, match="Invalid or expired"):
            await auth_manager.reset_password(
                token="invalid-token",
                new_password="NewSecurePass123!"
            )


@pytest.mark.asyncio
async def test_reset_password_expired_token():
    """Test password reset with expired token fails"""
    from datetime import timezone
    from melting.core.auth.auth_utils import hash_reset_token

    token = "expired-reset-token"
    # Use timezone-aware datetime
    expires_at = datetime.now(timezone.utc) - timedelta(hours=2)  # Expired 2 hours ago

    mock_user = User(
        id="test-user-id",
        username="testuser",
        email="test@example.com",
        password_hash=generate_password_hash("OldPassword123!"),
        is_active=True,
        password_reset_token_expires_at=expires_at,
        created_at=datetime.now(timezone.utc),
        updated_at=datetime.now(timezone.utc)
    )

    with patch('melting.core.dao.users_dao') as mock_dao:
        mock_dao.get_by_reset_token_hash = AsyncMock(return_value=mock_user)
        mock_dao.clear_password_reset_token = AsyncMock()

        with pytest.raises(ValidationException, match="expired"):
            await auth_manager.reset_password(
                token=token,
                new_password="NewSecurePass123!"
            )

        # Token should be cleared even though it's expired
        mock_dao.clear_password_reset_token.assert_called_once()


@pytest.mark.asyncio
async def test_reset_password_weak_new_password():
    """Test password reset fails when new password is too weak"""
    # No mocks needed - validation happens before token lookup
    with pytest.raises(ValidationException, match="at least 12 characters"):
        await auth_manager.reset_password(
            token="some-token",
            new_password="weak"
        )


@pytest.mark.asyncio
async def test_change_password_validates_strength():
    """Test change password validates new password strength"""
    mock_user = User(
        id="test-user-id",
        username="testuser",
        email="test@example.com",
        password_hash=generate_password_hash("OldSecurePass123!"),
        is_active=True,
        created_at=datetime.now(),
        updated_at=datetime.now()
    )

    with patch('melting.core.dao.users_dao') as mock_dao:
        mock_dao.get_by_id = AsyncMock(return_value=mock_user)

        # Try to change to a weak password
        with pytest.raises(ValidationException, match="at least 12 characters"):
            await auth_manager.change_user_password(
                user_id="test-user-id",
                current_password="OldSecurePass123!",
                new_password="weak"
            )


# ===========================================
# Account Locking Tests
# ===========================================

def test_account_not_locked_under_max_attempts():
    """Account should not be locked with fewer than MAX_LOGIN_ATTEMPTS"""
    from melting.core.auth.auth_utils import is_account_locked, MAX_LOGIN_ATTEMPTS

    # Under the limit - should NOT be locked
    assert is_account_locked(MAX_LOGIN_ATTEMPTS - 1, None) is False
    assert is_account_locked(0, None) is False
    assert is_account_locked(1, None) is False


def test_account_locked_at_max_attempts_with_future_lockout():
    """Account should be locked at MAX_LOGIN_ATTEMPTS with future lockout time"""
    from melting.core.auth.auth_utils import is_account_locked, MAX_LOGIN_ATTEMPTS

    # Locked until 1 hour in the future (using naive datetime for DB compatibility)
    locked_until = datetime.utcnow() + timedelta(hours=1)

    assert is_account_locked(MAX_LOGIN_ATTEMPTS, locked_until) is True
    assert is_account_locked(MAX_LOGIN_ATTEMPTS + 1, locked_until) is True


def test_account_not_locked_after_lockout_expires():
    """Account should not be locked after lockout time has passed"""
    from melting.core.auth.auth_utils import is_account_locked, MAX_LOGIN_ATTEMPTS

    # Locked until 1 hour AGO (expired)
    locked_until = datetime.utcnow() - timedelta(hours=1)

    assert is_account_locked(MAX_LOGIN_ATTEMPTS, locked_until) is False


def test_account_not_locked_without_lockout_time():
    """Account should not be locked if locked_until is None"""
    from melting.core.auth.auth_utils import is_account_locked, MAX_LOGIN_ATTEMPTS

    # At max attempts but no lockout time set
    assert is_account_locked(MAX_LOGIN_ATTEMPTS, None) is False


def test_calculate_lockout_time_is_future():
    """calculate_lockout_time should return a time in the future"""
    from melting.core.auth.auth_utils import calculate_lockout_time, LOCKOUT_DURATION_MINUTES

    lockout_time = calculate_lockout_time()
    now = datetime.utcnow()

    # Should be approximately LOCKOUT_DURATION_MINUTES in the future
    expected_min = now + timedelta(minutes=LOCKOUT_DURATION_MINUTES - 1)
    expected_max = now + timedelta(minutes=LOCKOUT_DURATION_MINUTES + 1)

    assert lockout_time > expected_min
    assert lockout_time < expected_max


@pytest.mark.asyncio
async def test_login_blocked_when_account_locked():
    """Login should fail when account is locked"""
    from melting.core.auth.auth_utils import MAX_LOGIN_ATTEMPTS

    # Mock user with account locked
    locked_until = datetime.utcnow() + timedelta(hours=1)
    mock_user = User(
        id="test-user-id",
        username="testuser",
        email="test@example.com",
        password_hash=generate_password_hash("TestPass123!"),
        is_active=True,
        failed_login_attempts=MAX_LOGIN_ATTEMPTS,
        locked_until=locked_until,
        created_at=datetime.now(),
        updated_at=datetime.now()
    )

    with patch('melting.core.dao.users_dao') as mock_dao:
        mock_dao.get_by_username = AsyncMock(return_value=mock_user)

        # Login should return None for locked account
        result = await auth_manager.login_user(
            username="testuser",
            password="TestPass123!"
        )

        assert result is None, "Login should fail for locked account"
