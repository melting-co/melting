"""
Tests for Gmail test user request feature.

Tests DAO, manager, and route layers for the request/approval workflow.
"""
from datetime import datetime, timedelta, timezone
from unittest.mock import patch

import jwt
import pytest

from melting.core.admin_manager import admin_manager
from melting.core.auth.auth_config import get_jwt_secret
from melting.core.auth.auth_utils import generate_password_hash
from melting.core.dao.users_dao import users_dao
from melting.core.exceptions import ValidationException
from melting.core.user_manager import user_manager


def _make_jwt(user_id: str, email: str, is_admin: bool) -> str:
    now = datetime.now(timezone.utc)
    payload = {
        "user_id": user_id,
        "email": email,
        "is_admin": is_admin,
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(hours=1)).timestamp()),
    }
    return jwt.encode(payload, get_jwt_secret(), algorithm="HS256")


class TestGmailTestRequestsDAO:
    """DAO-level tests for gmail_test_requests table."""

    @pytest.mark.asyncio
    async def test_create_request(self, test_user):
        """Create a pending gmail test request."""
        request = await users_dao.create_gmail_test_request(test_user.id)

        assert str(request["user_id"]) == test_user.id
        assert request["status"] == "pending"
        assert request["requested_at"] is not None
        assert request["resolved_at"] is None
        assert request["id"] is not None

    @pytest.mark.asyncio
    async def test_create_duplicate_request_raises(self, test_user):
        """Cannot create two requests for the same user."""
        await users_dao.create_gmail_test_request(test_user.id)

        with pytest.raises(ValidationException, match="already"):
            await users_dao.create_gmail_test_request(test_user.id)

    @pytest.mark.asyncio
    async def test_get_request(self, test_user):
        """Get request by user_id."""
        created = await users_dao.create_gmail_test_request(test_user.id)
        fetched = await users_dao.get_gmail_test_request(test_user.id)

        assert fetched is not None
        assert fetched["id"] == created["id"]
        assert fetched["status"] == "pending"

    @pytest.mark.asyncio
    async def test_get_request_none(self, test_user):
        """Returns None when no request exists."""
        result = await users_dao.get_gmail_test_request(test_user.id)
        assert result is None

    @pytest.mark.asyncio
    async def test_get_pending_requests(self, clean_database):
        """List pending requests with user email and signup date."""
        user1 = await users_dao.create(
            email="user1@test.com",
            password_hash=generate_password_hash("pass"),
        )
        user2 = await users_dao.create(
            email="user2@test.com",
            password_hash=generate_password_hash("pass"),
        )
        await users_dao.create_gmail_test_request(user1.id)
        await users_dao.create_gmail_test_request(user2.id)

        pending = await users_dao.get_pending_gmail_test_requests()

        assert len(pending) == 2
        emails = {r["user_email"] for r in pending}
        assert "user1@test.com" in emails
        assert "user2@test.com" in emails
        # Each should have signup_date
        for req in pending:
            assert "signup_date" in req

    @pytest.mark.asyncio
    async def test_resolve_request(self, clean_database):
        """Resolve a pending request."""
        user = await users_dao.create(
            email="requester@test.com",
            password_hash=generate_password_hash("pass"),
        )
        admin = await users_dao.create(
            email="admin@test.com",
            password_hash=generate_password_hash("pass"),
        )
        request = await users_dao.create_gmail_test_request(user.id)

        resolved = await users_dao.resolve_gmail_test_request(
            request["id"], admin.id
        )

        assert resolved["status"] == "resolved"
        assert resolved["resolved_at"] is not None
        assert str(resolved["resolved_by"]) == admin.id

    @pytest.mark.asyncio
    async def test_resolved_not_in_pending_list(self, clean_database):
        """Resolved requests don't appear in pending list."""
        user = await users_dao.create(
            email="requester@test.com",
            password_hash=generate_password_hash("pass"),
        )
        admin = await users_dao.create(
            email="admin@test.com",
            password_hash=generate_password_hash("pass"),
        )
        request = await users_dao.create_gmail_test_request(user.id)
        await users_dao.resolve_gmail_test_request(request["id"], admin.id)

        pending = await users_dao.get_pending_gmail_test_requests()
        assert len(pending) == 0


class TestGmailTestRequestsUserManager:
    """UserManager tests for gmail test request workflow."""

    @pytest.mark.asyncio
    async def test_submit_request(self, test_user):
        result = await user_manager.submit_gmail_test_request(test_user.id)

        assert result["status"] == "pending"
        assert result["requested_at"] is not None

    @pytest.mark.asyncio
    async def test_submit_duplicate_raises(self, test_user):
        await user_manager.submit_gmail_test_request(test_user.id)

        with pytest.raises(ValidationException, match="already"):
            await user_manager.submit_gmail_test_request(test_user.id)

    @pytest.mark.asyncio
    async def test_get_status_none(self, test_user):
        result = await user_manager.get_gmail_request_status(test_user.id)

        assert result["request_status"] == "none"
        assert result["requested_at"] is None
        assert result["resolved_at"] is None

    @pytest.mark.asyncio
    async def test_get_status_pending(self, test_user):
        await user_manager.submit_gmail_test_request(test_user.id)

        result = await user_manager.get_gmail_request_status(test_user.id)

        assert result["request_status"] == "pending"
        assert result["requested_at"] is not None

    @pytest.mark.asyncio
    async def test_get_status_resolved(self, clean_database):
        user = await users_dao.create(
            email="user@test.com",
            password_hash=generate_password_hash("pass"),
        )
        admin = await users_dao.create(
            email="admin@test.com",
            password_hash=generate_password_hash("pass"),
        )
        req = await users_dao.create_gmail_test_request(user.id)
        await users_dao.resolve_gmail_test_request(req["id"], admin.id)

        result = await user_manager.get_gmail_request_status(user.id)

        assert result["request_status"] == "resolved"
        assert result["resolved_at"] is not None

    @pytest.mark.asyncio
    async def test_can_use_gmail_no_request(self, test_user):
        can_use, reason = await user_manager.can_use_gmail(test_user.id)

        assert can_use is False
        assert "not approved" in reason.lower()

    @pytest.mark.asyncio
    async def test_can_use_gmail_pending(self, test_user):
        await user_manager.submit_gmail_test_request(test_user.id)

        can_use, reason = await user_manager.can_use_gmail(test_user.id)

        assert can_use is False
        assert "pending" in reason.lower()

    @pytest.mark.asyncio
    async def test_can_use_gmail_resolved_not_connected(self, clean_database):
        user = await users_dao.create(
            email="user@test.com",
            password_hash=generate_password_hash("pass"),
        )
        admin = await users_dao.create(
            email="admin@test.com",
            password_hash=generate_password_hash("pass"),
        )
        req = await users_dao.create_gmail_test_request(user.id)
        await users_dao.resolve_gmail_test_request(req["id"], admin.id)

        can_use, reason = await user_manager.can_use_gmail(user.id)

        assert can_use is False
        assert "connect" in reason.lower()

    @pytest.mark.asyncio
    async def test_can_use_gmail_connected(self, test_user):
        """Connected users bypass request flow entirely."""
        from datetime import datetime, timedelta, timezone

        await users_dao.update_gmail_credentials(
            user_id=test_user.id,
            access_token_encrypted=b"fake_token",
            refresh_token_encrypted=b"fake_refresh",
            expires_at=datetime.now(timezone.utc) + timedelta(hours=1),
            gmail_email="user@gmail.com",
        )

        can_use, reason = await user_manager.can_use_gmail(test_user.id)

        assert can_use is True
        assert reason == ""


class TestGmailTestRequestsAdminManager:
    """AdminManager tests for gmail test request workflow."""

    @pytest.mark.asyncio
    async def test_list_pending_requests(self, clean_database):
        user = await users_dao.create(
            email="user@test.com",
            password_hash=generate_password_hash("pass"),
        )
        await users_dao.create_gmail_test_request(user.id)

        result = await admin_manager.list_pending_gmail_requests()

        assert len(result) == 1
        assert result[0]["user_email"] == "user@test.com"

    @pytest.mark.asyncio
    @patch("melting.core.admin_manager.AdminManager._send_gmail_approval_email")
    async def test_resolve_request(self, mock_send_email, clean_database):
        mock_send_email.return_value = None
        user = await users_dao.create(
            email="user@test.com",
            password_hash=generate_password_hash("pass"),
        )
        admin = await users_dao.create(
            email="admin@test.com",
            password_hash=generate_password_hash("pass"),
        )
        req = await users_dao.create_gmail_test_request(user.id)

        result = await admin_manager.resolve_gmail_request(
            str(req["id"]), admin.id
        )

        assert result["status"] == "resolved"
        assert result["email_sent"] is True
        mock_send_email.assert_called_once()


class TestGmailTestRequestRoutes:
    """Route-level tests for gmail test request endpoints."""

    @pytest.mark.asyncio
    async def test_get_status_no_request(self, client, test_user):
        token = _make_jwt(test_user.id, test_user.email, is_admin=False)
        response = await client.get(
            "/api/gmail/test-request/status",
            headers={"Authorization": f"Bearer {token}"},
        )

        assert response.status_code == 200
        data = response.json()["data"]
        assert data["request_status"] == "none"

    @pytest.mark.asyncio
    async def test_submit_request(self, client, test_user):
        token = _make_jwt(test_user.id, test_user.email, is_admin=False)
        response = await client.post(
            "/api/gmail/test-request",
            headers={"Authorization": f"Bearer {token}"},
        )

        assert response.status_code == 200
        data = response.json()["data"]
        assert data["status"] == "pending"

    @pytest.mark.asyncio
    async def test_submit_duplicate_returns_400(self, client, test_user):
        token = _make_jwt(test_user.id, test_user.email, is_admin=False)
        await client.post(
            "/api/gmail/test-request",
            headers={"Authorization": f"Bearer {token}"},
        )
        response = await client.post(
            "/api/gmail/test-request",
            headers={"Authorization": f"Bearer {token}"},
        )

        assert response.status_code == 400

    @pytest.mark.asyncio
    async def test_admin_list_requests(self, client, clean_database):
        user = await users_dao.create(
            email="user@test.com",
            password_hash=generate_password_hash("pass"),
        )
        admin = await users_dao.create(
            email="admin@test.com",
            password_hash=generate_password_hash("pass"),
        )
        await users_dao.set_admin_status(admin.id, True)
        await users_dao.create_gmail_test_request(user.id)

        token = _make_jwt(admin.id, admin.email, is_admin=True)
        response = await client.get(
            "/api/admin/gmail-test-requests",
            headers={"Authorization": f"Bearer {token}"},
        )

        assert response.status_code == 200
        data = response.json()["data"]
        assert data["count"] == 1
        assert data["requests"][0]["user_email"] == "user@test.com"

    @pytest.mark.asyncio
    async def test_admin_list_requires_admin(self, client, second_user):
        token = _make_jwt(second_user.id, second_user.email, is_admin=False)
        response = await client.get(
            "/api/admin/gmail-test-requests",
            headers={"Authorization": f"Bearer {token}"},
        )

        assert response.status_code == 403

    @pytest.mark.asyncio
    @patch("melting.core.admin_manager.AdminManager._send_gmail_approval_email")
    async def test_admin_resolve_request(self, mock_send_email, client, clean_database):
        mock_send_email.return_value = None
        user = await users_dao.create(
            email="user@test.com",
            password_hash=generate_password_hash("pass"),
        )
        admin = await users_dao.create(
            email="admin@test.com",
            password_hash=generate_password_hash("pass"),
        )
        await users_dao.set_admin_status(admin.id, True)
        req = await users_dao.create_gmail_test_request(user.id)

        token = _make_jwt(admin.id, admin.email, is_admin=True)
        response = await client.post(
            f"/api/admin/gmail-test-requests/{req['id']}/resolve",
            headers={"Authorization": f"Bearer {token}"},
        )

        assert response.status_code == 200
        data = response.json()["data"]
        assert data["status"] == "resolved"
        assert data["email_sent"] is True
