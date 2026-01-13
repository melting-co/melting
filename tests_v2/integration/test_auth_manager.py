"""Integration tests for AuthManager (V2: email-only auth)"""
import pytest
from datetime import datetime, timedelta
from unittest.mock import AsyncMock, patch
from melting_v2.core.auth.auth_manager import auth_manager
from melting_v2.core.auth.auth_utils import generate_password_hash
from melting_v2.core.dao.models import User
from melting_v2.core.exceptions import ValidationException


def create_mock_user(
    user_id: str = "test-user-id",
    email: str = "test@example.com",
    password: str = "TestPass123!",
    is_active: bool = True,
    failed_login_attempts: int = 0,
    locked_until: datetime = None,
    first_name: str = None,
    password_reset_token_expires_at: datetime = None,
) -> User:
    """Helper to create a mock User with V2 schema (no username)"""
    return User(
        id=user_id,
        email=email,
        password_hash=generate_password_hash(password),
        is_active=is_active,
        is_admin=False,
        must_change_password=False,
        failed_login_attempts=failed_login_attempts,
        locked_until=locked_until,
        first_name=first_name,
        password_reset_token_expires_at=password_reset_token_expires_at,
        created_at=datetime.now(),
        updated_at=datetime.now(),
    )


# ===========================================
# Registration Tests (V2: email-only)
# ===========================================

@pytest.mark.asyncio
async def test_register_user():
    """Test user registration (V2: email-only, no username)"""
    mock_user = create_mock_user(
        email="new@example.com",
        password="SecurePass123!",
    )

    with patch('melting_v2.core.dao.users_dao') as mock_dao:
        # Setup mocks - no existing user
        mock_dao.get_by_email = AsyncMock(return_value=None)
        mock_dao.create = AsyncMock(return_value=mock_user)

        # Call manager - password must meet strength requirements
        user = await auth_manager.register_user(
            email="new@example.com",
            password="SecurePass123!"
        )

        # Assertions
        assert user.email == "new@example.com"
        assert user.is_active is True

        # Verify DAO was called
        mock_dao.get_by_email.assert_called_once_with("new@example.com")
        mock_dao.create.assert_called_once()


@pytest.mark.asyncio
async def test_register_duplicate_email():
    """Test registration with duplicate email fails"""
    existing_user = create_mock_user(email="test@example.com")

    with patch('melting_v2.core.dao.users_dao') as mock_dao:
        mock_dao.get_by_email = AsyncMock(return_value=existing_user)

        with pytest.raises(ValidationException, match="Email already exists"):
            await auth_manager.register_user(
                email="test@example.com",
                password="ValidPassword1!"
            )

        mock_dao.get_by_email.assert_called_once_with("test@example.com")
        mock_dao.create.assert_not_called()


@pytest.mark.asyncio
async def test_register_weak_password():
    """Test registration with weak password fails - must be at least 12 characters"""
    with pytest.raises(ValidationException, match="at least 12 characters"):
        await auth_manager.register_user(
            email="new@example.com",
            password="weak"
        )


@pytest.mark.asyncio
async def test_register_password_missing_uppercase():
    """Test registration fails when password is missing uppercase"""
    with pytest.raises(ValidationException, match="uppercase"):
        await auth_manager.register_user(
            email="new@example.com",
            password="alllowercase123!"
        )


@pytest.mark.asyncio
async def test_register_password_missing_special_char():
    """Test registration fails when password is missing special character"""
    with pytest.raises(ValidationException, match="special character"):
        await auth_manager.register_user(
            email="new@example.com",
            password="NoSpecialChar123"
        )


# ===========================================
# Login Tests (V2: email-only)
# ===========================================

@pytest.mark.asyncio
async def test_login_success():
    """Test successful login with email"""
    mock_user = create_mock_user(
        email="test@example.com",
        password="testpass123",
    )

    with patch('melting_v2.core.dao.users_dao') as mock_dao:
        mock_dao.get_by_email = AsyncMock(return_value=mock_user)
        mock_dao.update_last_login = AsyncMock()

        result = await auth_manager.login_user(
            email="test@example.com",
            password="testpass123"
        )

        assert result is not None
        assert "token" in result
        assert result["user_id"] == "test-user-id"
        assert result["email"] == "test@example.com"
        assert isinstance(result["token"], str)
        # V2: No username in result
        assert "username" not in result

        mock_dao.get_by_email.assert_called_once_with("test@example.com")


@pytest.mark.asyncio
async def test_login_wrong_password():
    """Test login with wrong password fails"""
    mock_user = create_mock_user(
        email="test@example.com",
        password="testpass123",
    )

    with patch('melting_v2.core.dao.users_dao') as mock_dao:
        mock_dao.get_by_email = AsyncMock(return_value=mock_user)
        mock_dao.update_failed_login = AsyncMock()

        result = await auth_manager.login_user(
            email="test@example.com",
            password="wrongpassword"
        )

        assert result is None
        mock_dao.get_by_email.assert_called_once_with("test@example.com")
        mock_dao.update_failed_login.assert_called_once()


@pytest.mark.asyncio
async def test_login_nonexistent_user():
    """Test login with nonexistent email fails"""
    with patch('melting_v2.core.dao.users_dao') as mock_dao:
        mock_dao.get_by_email = AsyncMock(return_value=None)

        result = await auth_manager.login_user(
            email="nonexistent@example.com",
            password="password123"
        )

        assert result is None
        mock_dao.get_by_email.assert_called_once_with("nonexistent@example.com")


# ===========================================
# Password Reset Tests
# ===========================================

@pytest.mark.asyncio
async def test_request_password_reset_existing_user():
    """Test password reset request for existing user"""
    mock_user = create_mock_user(email="test@example.com")

    with patch('melting_v2.core.dao.users_dao') as mock_dao, \
         patch.object(auth_manager, '_send_password_reset_email', new_callable=AsyncMock) as mock_send:
        mock_dao.get_by_email = AsyncMock(return_value=mock_user)
        mock_dao.store_password_reset_token = AsyncMock()

        result = await auth_manager.request_password_reset("test@example.com")

        # Should always return success (security - don't reveal if email exists)
        assert result["status"] == "success"
        assert "If an account exists" in result["message"]

        mock_dao.get_by_email.assert_called_once_with("test@example.com")
        mock_dao.store_password_reset_token.assert_called_once()
        mock_send.assert_called_once()


@pytest.mark.asyncio
async def test_request_password_reset_nonexistent_user():
    """Test password reset request for non-existent user still returns success"""
    with patch('melting_v2.core.dao.users_dao') as mock_dao:
        mock_dao.get_by_email = AsyncMock(return_value=None)

        result = await auth_manager.request_password_reset("nonexistent@example.com")

        assert result["status"] == "success"
        assert "If an account exists" in result["message"]

        mock_dao.get_by_email.assert_called_once_with("nonexistent@example.com")
        mock_dao.store_password_reset_token.assert_not_called()


@pytest.mark.asyncio
async def test_request_password_reset_inactive_user():
    """Test password reset request for inactive user returns success but doesn't send email"""
    mock_user = create_mock_user(email="test@example.com", is_active=False)

    with patch('melting_v2.core.dao.users_dao') as mock_dao:
        mock_dao.get_by_email = AsyncMock(return_value=mock_user)

        result = await auth_manager.request_password_reset("test@example.com")

        assert result["status"] == "success"
        mock_dao.store_password_reset_token.assert_not_called()


@pytest.mark.asyncio
async def test_reset_password_valid_token():
    """Test password reset with valid token"""
    from datetime import timezone
    from melting_v2.core.auth.auth_utils import hash_reset_token

    token = "valid-reset-token-12345"
    token_hash = hash_reset_token(token)
    expires_at = datetime.now(timezone.utc) + timedelta(hours=1)

    mock_user = create_mock_user(
        email="test@example.com",
        password_reset_token_expires_at=expires_at,
    )

    with patch('melting_v2.core.dao.users_dao') as mock_dao:
        mock_dao.get_by_reset_token_hash = AsyncMock(return_value=mock_user)
        mock_dao.update_password = AsyncMock()
        mock_dao.clear_password_reset_token = AsyncMock()

        result = await auth_manager.reset_password(
            token=token,
            new_password="NewSecurePass123!"
        )

        assert result["status"] == "success"
        assert "successfully" in result["message"].lower()

        mock_dao.get_by_reset_token_hash.assert_called_once_with(token_hash)
        mock_dao.update_password.assert_called_once()
        mock_dao.clear_password_reset_token.assert_called_once_with("test-user-id")


@pytest.mark.asyncio
async def test_reset_password_invalid_token():
    """Test password reset with invalid token fails"""
    with patch('melting_v2.core.dao.users_dao') as mock_dao:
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
    from melting_v2.core.auth.auth_utils import hash_reset_token

    token = "expired-reset-token"
    expires_at = datetime.now(timezone.utc) - timedelta(hours=2)

    mock_user = create_mock_user(
        email="test@example.com",
        password_reset_token_expires_at=expires_at,
    )

    with patch('melting_v2.core.dao.users_dao') as mock_dao:
        mock_dao.get_by_reset_token_hash = AsyncMock(return_value=mock_user)
        mock_dao.clear_password_reset_token = AsyncMock()

        with pytest.raises(ValidationException, match="expired"):
            await auth_manager.reset_password(
                token=token,
                new_password="NewSecurePass123!"
            )

        mock_dao.clear_password_reset_token.assert_called_once()


@pytest.mark.asyncio
async def test_reset_password_weak_new_password():
    """Test password reset fails when new password is too weak"""
    with pytest.raises(ValidationException, match="at least 12 characters"):
        await auth_manager.reset_password(
            token="some-token",
            new_password="weak"
        )


@pytest.mark.asyncio
async def test_change_password_validates_strength():
    """Test change password validates new password strength"""
    mock_user = create_mock_user(
        email="test@example.com",
        password="OldSecurePass123!",
    )

    with patch('melting_v2.core.dao.users_dao') as mock_dao:
        mock_dao.get_by_id = AsyncMock(return_value=mock_user)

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
    from melting_v2.core.auth.auth_utils import is_account_locked, MAX_LOGIN_ATTEMPTS

    assert is_account_locked(MAX_LOGIN_ATTEMPTS - 1, None) is False
    assert is_account_locked(0, None) is False
    assert is_account_locked(1, None) is False


def test_account_locked_at_max_attempts_with_future_lockout():
    """Account should be locked at MAX_LOGIN_ATTEMPTS with future lockout time"""
    from melting_v2.core.auth.auth_utils import is_account_locked, MAX_LOGIN_ATTEMPTS

    locked_until = datetime.utcnow() + timedelta(hours=1)

    assert is_account_locked(MAX_LOGIN_ATTEMPTS, locked_until) is True
    assert is_account_locked(MAX_LOGIN_ATTEMPTS + 1, locked_until) is True


def test_account_not_locked_after_lockout_expires():
    """Account should not be locked after lockout time has passed"""
    from melting_v2.core.auth.auth_utils import is_account_locked, MAX_LOGIN_ATTEMPTS

    locked_until = datetime.utcnow() - timedelta(hours=1)

    assert is_account_locked(MAX_LOGIN_ATTEMPTS, locked_until) is False


def test_account_not_locked_without_lockout_time():
    """Account should not be locked if locked_until is None"""
    from melting_v2.core.auth.auth_utils import is_account_locked, MAX_LOGIN_ATTEMPTS

    assert is_account_locked(MAX_LOGIN_ATTEMPTS, None) is False


def test_calculate_lockout_time_is_future():
    """calculate_lockout_time should return a time in the future"""
    from melting_v2.core.auth.auth_utils import calculate_lockout_time, LOCKOUT_DURATION_MINUTES

    lockout_time = calculate_lockout_time()
    now = datetime.utcnow()

    expected_min = now + timedelta(minutes=LOCKOUT_DURATION_MINUTES - 1)
    expected_max = now + timedelta(minutes=LOCKOUT_DURATION_MINUTES + 1)

    assert lockout_time > expected_min
    assert lockout_time < expected_max


@pytest.mark.asyncio
async def test_login_blocked_when_account_locked():
    """Login should fail when account is locked"""
    from melting_v2.core.auth.auth_utils import MAX_LOGIN_ATTEMPTS

    locked_until = datetime.utcnow() + timedelta(hours=1)
    mock_user = create_mock_user(
        email="test@example.com",
        password="TestPass123!",
        failed_login_attempts=MAX_LOGIN_ATTEMPTS,
        locked_until=locked_until,
    )

    with patch('melting_v2.core.dao.users_dao') as mock_dao:
        mock_dao.get_by_email = AsyncMock(return_value=mock_user)

        result = await auth_manager.login_user(
            email="test@example.com",
            password="TestPass123!"
        )

        assert result is None, "Login should fail for locked account"
