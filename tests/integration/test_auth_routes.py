"""Tests for Auth API routes."""

import uuid
from datetime import datetime, timedelta, timezone

import jwt
import pytest

from melting.core.auth.auth_config import get_jwt_secret
from melting.core.auth.auth_utils import generate_password_hash, hash_reset_token


def _make_jwt(user_id: str, email: str, is_admin: bool = False) -> str:
    """Generate a JWT token for testing."""
    now = datetime.now(timezone.utc)
    payload = {
        "user_id": user_id,
        "email": email,
        "is_admin": is_admin,
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(hours=1)).timestamp()),
    }
    return jwt.encode(payload, get_jwt_secret(), algorithm="HS256")


class TestRegister:
    """Tests for POST /api/auth/register endpoint."""

    @pytest.mark.asyncio
    async def test_register_success(self, client, clean_database):
        """Test successful user registration."""
        unique_id = uuid.uuid4().hex[:8]
        email = f"newuser_{unique_id}@example.com"

        response = await client.post(
            "/api/auth/register",
            json={
                "email": email,
                "password": "SecurePass123!",
            },
        )

        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "success"
        assert data["data"]["email"] == email
        assert "user_id" in data["data"]

    @pytest.mark.asyncio
    async def test_register_invalid_email(self, client, clean_database):
        """Test registration with invalid email format."""
        response = await client.post(
            "/api/auth/register",
            json={
                "email": "not-an-email",
                "password": "SecurePass123!",
            },
        )

        assert response.status_code == 422

    @pytest.mark.asyncio
    async def test_register_weak_password(self, client, clean_database):
        """Test registration with weak password."""
        unique_id = uuid.uuid4().hex[:8]
        email = f"newuser_{unique_id}@example.com"

        response = await client.post(
            "/api/auth/register",
            json={
                "email": email,
                "password": "weak",
            },
        )

        assert response.status_code == 400

    @pytest.mark.asyncio
    async def test_register_duplicate_email(self, client, test_user):
        """Test registration with already existing email."""
        response = await client.post(
            "/api/auth/register",
            json={
                "email": test_user.email,
                "password": "SecurePass123!",
            },
        )

        assert response.status_code == 400


class TestLogin:
    """Tests for POST /api/auth/login endpoint."""

    @pytest.mark.asyncio
    async def test_login_success(self, client, test_user):
        """Test successful login."""
        response = await client.post(
            "/api/auth/login",
            json={
                "email": test_user.email,
                "password": "TestPass123!",
            },
        )

        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "success"
        assert data["data"]["email"] == test_user.email
        assert data["data"]["user_id"] == test_user.id
        assert "token" in data["data"]

    @pytest.mark.asyncio
    async def test_login_invalid_password(self, client, test_user):
        """Test login with wrong password."""
        response = await client.post(
            "/api/auth/login",
            json={
                "email": test_user.email,
                "password": "WrongPassword123!",
            },
        )

        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "failed"

    @pytest.mark.asyncio
    async def test_login_nonexistent_email(self, client, clean_database):
        """Test login with email that does not exist."""
        response = await client.post(
            "/api/auth/login",
            json={
                "email": "nonexistent@example.com",
                "password": "SomePassword123!",
            },
        )

        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "failed"


class TestLogout:
    """Tests for POST /api/auth/logout endpoint."""

    @pytest.mark.asyncio
    async def test_logout_success(self, client, test_user):
        """Test successful logout with Bearer token."""
        token = _make_jwt(test_user.id, test_user.email)

        response = await client.post(
            "/api/auth/logout",
            headers={"Authorization": f"Bearer {token}"},
        )

        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "success"

    @pytest.mark.asyncio
    async def test_logout_no_token(self, client):
        """Test logout without any session/token."""
        response = await client.post("/api/auth/logout")

        assert response.status_code == 401


class TestGetCurrentUser:
    """Tests for GET /api/auth/me endpoint."""

    @pytest.mark.asyncio
    async def test_get_current_user_success(self, client, test_user):
        """Test getting current user info."""
        token = _make_jwt(test_user.id, test_user.email, is_admin=True)

        response = await client.get(
            "/api/auth/me",
            headers={"Authorization": f"Bearer {token}"},
        )

        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "success"
        assert data["data"]["user_id"] == test_user.id
        assert data["data"]["email"] == test_user.email

    @pytest.mark.asyncio
    async def test_get_current_user_no_auth(self, client):
        """Test getting current user without authentication."""
        response = await client.get("/api/auth/me")

        assert response.status_code == 401

    @pytest.mark.asyncio
    async def test_get_current_user_expired_token(self, client, test_user):
        """Test getting current user with expired token."""
        past = datetime.now(timezone.utc) - timedelta(hours=2)
        payload = {
            "user_id": test_user.id,
            "email": test_user.email,
            "is_admin": False,
            "iat": int(past.timestamp()),
            "exp": int((past + timedelta(hours=1)).timestamp()),
        }
        expired_token = jwt.encode(payload, get_jwt_secret(), algorithm="HS256")

        response = await client.get(
            "/api/auth/me",
            headers={"Authorization": f"Bearer {expired_token}"},
        )

        assert response.status_code == 401


class TestChangePassword:
    """Tests for POST /api/auth/change-password endpoint."""

    @pytest.mark.asyncio
    async def test_change_password_success(self, client, test_user):
        """Test successful password change."""
        token = _make_jwt(test_user.id, test_user.email)

        response = await client.post(
            "/api/auth/change-password",
            json={
                "current_password": "TestPass123!",
                "new_password": "NewSecurePass456!",
            },
            headers={"Authorization": f"Bearer {token}"},
        )

        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "success"

    @pytest.mark.asyncio
    async def test_change_password_wrong_current(self, client, test_user):
        """Test password change with wrong current password."""
        token = _make_jwt(test_user.id, test_user.email)

        response = await client.post(
            "/api/auth/change-password",
            json={
                "current_password": "WrongCurrentPass123!",
                "new_password": "NewSecurePass456!",
            },
            headers={"Authorization": f"Bearer {token}"},
        )

        assert response.status_code == 400

    @pytest.mark.asyncio
    async def test_change_password_weak_new_password(self, client, test_user):
        """Test password change with weak new password."""
        token = _make_jwt(test_user.id, test_user.email)

        response = await client.post(
            "/api/auth/change-password",
            json={
                "current_password": "TestPass123!",
                "new_password": "weak",
            },
            headers={"Authorization": f"Bearer {token}"},
        )

        assert response.status_code == 400

    @pytest.mark.asyncio
    async def test_change_password_no_auth(self, client):
        """Test password change without authentication."""
        response = await client.post(
            "/api/auth/change-password",
            json={
                "current_password": "SomePass123!",
                "new_password": "NewPass456!",
            },
        )

        assert response.status_code == 401


class TestForgotPassword:
    """Tests for POST /api/auth/forgot-password endpoint."""

    @pytest.mark.asyncio
    async def test_forgot_password_existing_user(self, client, test_user):
        """Test forgot password for existing user."""
        response = await client.post(
            "/api/auth/forgot-password",
            json={"email": test_user.email},
        )

        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "success"

    @pytest.mark.asyncio
    async def test_forgot_password_nonexistent_user(self, client, clean_database):
        """Test forgot password for non-existent user (should still return success)."""
        response = await client.post(
            "/api/auth/forgot-password",
            json={"email": "nonexistent@example.com"},
        )

        # Should return success to prevent email enumeration
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "success"


class TestResetPassword:
    """Tests for POST /api/auth/reset-password endpoint."""

    @pytest.mark.asyncio
    async def test_reset_password_success(self, client, test_user):
        """Test successful password reset with valid token."""
        from melting.core.auth.auth_utils import generate_reset_token
        from melting.core.dao.users_dao import users_dao

        token, expires_at = generate_reset_token()
        token_hash = hash_reset_token(token)
        await users_dao.store_password_reset_token(
            user_id=test_user.id,
            token_hash=token_hash,
            expires_at=expires_at,
        )

        response = await client.post(
            "/api/auth/reset-password",
            json={
                "token": token,
                "new_password": "ResetPass789!",
            },
        )

        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "success"

    @pytest.mark.asyncio
    async def test_reset_password_invalid_token(self, client, clean_database):
        """Test password reset with invalid token."""
        response = await client.post(
            "/api/auth/reset-password",
            json={
                "token": "invalid-reset-token",
                "new_password": "NewPass123!",
            },
        )

        assert response.status_code == 400

    @pytest.mark.asyncio
    async def test_reset_password_weak_new_password(self, client, test_user):
        """Test password reset with weak new password."""
        from melting.core.auth.auth_utils import generate_reset_token
        from melting.core.dao.users_dao import users_dao

        token, expires_at = generate_reset_token()
        token_hash = hash_reset_token(token)
        await users_dao.store_password_reset_token(
            user_id=test_user.id,
            token_hash=token_hash,
            expires_at=expires_at,
        )

        response = await client.post(
            "/api/auth/reset-password",
            json={
                "token": token,
                "new_password": "weak",
            },
        )

        assert response.status_code == 400
