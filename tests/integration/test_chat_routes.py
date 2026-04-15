"""Integration tests for Chat API routes.

Tests session CRUD, message sending, and message retrieval via the HTTP layer.
The claude_managed_agent_client is mocked to avoid real Anthropic API calls.
"""

from datetime import datetime, timedelta, timezone
from unittest.mock import AsyncMock, patch

import jwt
import pytest

from melting.core.auth.auth_config import get_jwt_secret
from melting.infra.database import acquire_connection, release_connection

pytestmark = pytest.mark.integration


def _make_jwt(user_id: str, email: str) -> str:
    now = datetime.now(timezone.utc)
    payload = {
        "user_id": user_id,
        "email": email,
        "is_admin": False,
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(hours=1)).timestamp()),
    }
    return jwt.encode(payload, get_jwt_secret(), algorithm="HS256")


@pytest.fixture(autouse=True)
async def clean_agent_tables(clean_database):
    """Truncate agent/chat tables before each test."""
    managed_conn = await acquire_connection()
    try:
        conn = managed_conn.connection
        await conn.execute("""
            TRUNCATE TABLE chat_messages, agent_runs, chat_sessions CASCADE
        """)
        yield
    finally:
        await release_connection(managed_conn)


class TestCreateSession:
    """Tests for POST /api/chat/sessions."""

    @pytest.mark.asyncio
    async def test_creates_session_returns_201(self, client, test_user):
        token = _make_jwt(test_user.id, test_user.email)

        response = await client.post(
            "/api/chat/sessions",
            json={},
            headers={"Authorization": f"Bearer {token}"},
        )

        assert response.status_code == 201
        data = response.json()
        assert data["status"] == "success"
        assert data["data"]["user_id"] == test_user.id
        assert data["data"]["status"] == "active"

    @pytest.mark.asyncio
    async def test_creates_session_with_model(self, client, test_user):
        token = _make_jwt(test_user.id, test_user.email)

        response = await client.post(
            "/api/chat/sessions",
            json={"model": "claude-sonnet-4-6"},
            headers={"Authorization": f"Bearer {token}"},
        )

        assert response.status_code == 201
        data = response.json()
        assert data["data"]["model"] == "claude-sonnet-4-6"

    @pytest.mark.asyncio
    async def test_requires_auth(self, client):
        response = await client.post("/api/chat/sessions", json={})

        assert response.status_code == 401


class TestListSessions:
    """Tests for GET /api/chat/sessions."""

    @pytest.mark.asyncio
    async def test_returns_empty_list_initially(self, client, test_user):
        token = _make_jwt(test_user.id, test_user.email)

        response = await client.get(
            "/api/chat/sessions",
            headers={"Authorization": f"Bearer {token}"},
        )

        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "success"
        assert data["data"] == []

    @pytest.mark.asyncio
    async def test_returns_created_sessions(self, client, test_user):
        token = _make_jwt(test_user.id, test_user.email)
        await client.post(
            "/api/chat/sessions",
            json={},
            headers={"Authorization": f"Bearer {token}"},
        )

        response = await client.get(
            "/api/chat/sessions",
            headers={"Authorization": f"Bearer {token}"},
        )

        assert response.status_code == 200
        data = response.json()
        assert len(data["data"]) == 1

    @pytest.mark.asyncio
    async def test_status_filter(self, client, test_user):
        token = _make_jwt(test_user.id, test_user.email)
        await client.post(
            "/api/chat/sessions",
            json={},
            headers={"Authorization": f"Bearer {token}"},
        )

        response = await client.get(
            "/api/chat/sessions?status=archived",
            headers={"Authorization": f"Bearer {token}"},
        )

        assert response.status_code == 200
        assert response.json()["data"] == []

    @pytest.mark.asyncio
    async def test_requires_auth(self, client):
        response = await client.get("/api/chat/sessions")

        assert response.status_code == 401


class TestGetSession:
    """Tests for GET /api/chat/sessions/{session_id}."""

    @pytest.mark.asyncio
    async def test_returns_session(self, client, test_user):
        token = _make_jwt(test_user.id, test_user.email)
        create_resp = await client.post(
            "/api/chat/sessions",
            json={},
            headers={"Authorization": f"Bearer {token}"},
        )
        session_id = create_resp.json()["data"]["id"]

        response = await client.get(
            f"/api/chat/sessions/{session_id}",
            headers={"Authorization": f"Bearer {token}"},
        )

        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "success"
        assert data["data"]["id"] == session_id

    @pytest.mark.asyncio
    async def test_returns_404_for_nonexistent(self, client, test_user):
        token = _make_jwt(test_user.id, test_user.email)

        response = await client.get(
            "/api/chat/sessions/00000000-0000-0000-0000-000000000000",
            headers={"Authorization": f"Bearer {token}"},
        )

        assert response.status_code == 404

    @pytest.mark.asyncio
    async def test_requires_auth(self, client):
        response = await client.get(
            "/api/chat/sessions/00000000-0000-0000-0000-000000000000"
        )

        assert response.status_code == 401


class TestUpdateSession:
    """Tests for PATCH /api/chat/sessions/{session_id}."""

    @pytest.mark.asyncio
    async def test_updates_title(self, client, test_user):
        token = _make_jwt(test_user.id, test_user.email)
        create_resp = await client.post(
            "/api/chat/sessions",
            json={},
            headers={"Authorization": f"Bearer {token}"},
        )
        session_id = create_resp.json()["data"]["id"]

        response = await client.patch(
            f"/api/chat/sessions/{session_id}",
            json={"title": "My chat session"},
            headers={"Authorization": f"Bearer {token}"},
        )

        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "success"
        assert data["data"]["title"] == "My chat session"

    @pytest.mark.asyncio
    async def test_updates_status(self, client, test_user):
        token = _make_jwt(test_user.id, test_user.email)
        create_resp = await client.post(
            "/api/chat/sessions",
            json={},
            headers={"Authorization": f"Bearer {token}"},
        )
        session_id = create_resp.json()["data"]["id"]

        response = await client.patch(
            f"/api/chat/sessions/{session_id}",
            json={"status": "archived"},
            headers={"Authorization": f"Bearer {token}"},
        )

        assert response.status_code == 200
        assert response.json()["data"]["status"] == "archived"

    @pytest.mark.asyncio
    async def test_requires_auth(self, client):
        response = await client.patch(
            "/api/chat/sessions/00000000-0000-0000-0000-000000000000",
            json={"title": "Title"},
        )

        assert response.status_code == 401


class TestDeleteSession:
    """Tests for DELETE /api/chat/sessions/{session_id}."""

    @pytest.mark.asyncio
    async def test_deletes_session_returns_204(self, client, test_user):
        token = _make_jwt(test_user.id, test_user.email)
        create_resp = await client.post(
            "/api/chat/sessions",
            json={},
            headers={"Authorization": f"Bearer {token}"},
        )
        session_id = create_resp.json()["data"]["id"]

        response = await client.delete(
            f"/api/chat/sessions/{session_id}",
            headers={"Authorization": f"Bearer {token}"},
        )

        assert response.status_code == 204

    @pytest.mark.asyncio
    async def test_deleted_session_no_longer_found(self, client, test_user):
        token = _make_jwt(test_user.id, test_user.email)
        create_resp = await client.post(
            "/api/chat/sessions",
            json={},
            headers={"Authorization": f"Bearer {token}"},
        )
        session_id = create_resp.json()["data"]["id"]
        await client.delete(
            f"/api/chat/sessions/{session_id}",
            headers={"Authorization": f"Bearer {token}"},
        )

        response = await client.get(
            f"/api/chat/sessions/{session_id}",
            headers={"Authorization": f"Bearer {token}"},
        )

        assert response.status_code == 404

    @pytest.mark.asyncio
    async def test_returns_404_for_nonexistent(self, client, test_user):
        token = _make_jwt(test_user.id, test_user.email)

        response = await client.delete(
            "/api/chat/sessions/00000000-0000-0000-0000-000000000000",
            headers={"Authorization": f"Bearer {token}"},
        )

        assert response.status_code == 404

    @pytest.mark.asyncio
    async def test_requires_auth(self, client):
        response = await client.delete(
            "/api/chat/sessions/00000000-0000-0000-0000-000000000000"
        )

        assert response.status_code == 401


class TestSendMessage:
    """Tests for POST /api/chat/sessions/{session_id}/messages."""

    @pytest.mark.asyncio
    async def test_send_message_returns_201(self, client, test_user):
        token = _make_jwt(test_user.id, test_user.email)
        create_resp = await client.post(
            "/api/chat/sessions",
            json={},
            headers={"Authorization": f"Bearer {token}"},
        )
        session_id = create_resp.json()["data"]["id"]

        with patch(
            "melting.core.agent.agent_manager._anthropic_client", new="fake-client",
        ), patch(
            "melting.core.agent.claude_managed_agent_client.create_session",
            new_callable=AsyncMock,
            return_value="ma-session-123",
        ), patch(
            "melting.core.agent.agent_stream.run_turn",
            new_callable=AsyncMock,
        ), patch(
            "melting.core.dao.platform_credits_dao.platform_credits_dao.get_balance",
            new_callable=AsyncMock,
            return_value={"balance_cents": 10000},
        ):
            response = await client.post(
                f"/api/chat/sessions/{session_id}/messages",
                json={"content": "Find me software engineering jobs"},
                headers={"Authorization": f"Bearer {token}"},
            )

        assert response.status_code == 201
        data = response.json()
        assert data["status"] == "success"
        assert data["data"]["session_id"] == session_id

    @pytest.mark.asyncio
    async def test_send_message_returns_404_for_missing_session(self, client, test_user):
        token = _make_jwt(test_user.id, test_user.email)

        with patch(
            "melting.core.agent.agent_manager._anthropic_client", new="fake-client",
        ), patch(
            "melting.core.agent.claude_managed_agent_client.create_session",
            new_callable=AsyncMock,
            return_value="ma-session-123",
        ), patch(
            "melting.core.agent.agent_stream.run_turn",
            new_callable=AsyncMock,
        ):
            response = await client.post(
                "/api/chat/sessions/00000000-0000-0000-0000-000000000000/messages",
                json={"content": "Hello"},
                headers={"Authorization": f"Bearer {token}"},
            )

        assert response.status_code == 404

    @pytest.mark.asyncio
    async def test_send_message_requires_content(self, client, test_user):
        token = _make_jwt(test_user.id, test_user.email)

        response = await client.post(
            "/api/chat/sessions/00000000-0000-0000-0000-000000000000/messages",
            json={},
            headers={"Authorization": f"Bearer {token}"},
        )

        assert response.status_code == 422

    @pytest.mark.asyncio
    async def test_requires_auth(self, client):
        response = await client.post(
            "/api/chat/sessions/00000000-0000-0000-0000-000000000000/messages",
            json={"content": "Hello"},
        )

        assert response.status_code == 401


class TestGetMessages:
    """Tests for GET /api/chat/sessions/{session_id}/messages."""

    @pytest.mark.asyncio
    async def test_returns_empty_list_for_new_session(self, client, test_user):
        token = _make_jwt(test_user.id, test_user.email)
        create_resp = await client.post(
            "/api/chat/sessions",
            json={},
            headers={"Authorization": f"Bearer {token}"},
        )
        session_id = create_resp.json()["data"]["id"]

        response = await client.get(
            f"/api/chat/sessions/{session_id}/messages",
            headers={"Authorization": f"Bearer {token}"},
        )

        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "success"
        assert data["data"] == []

    @pytest.mark.asyncio
    async def test_returns_404_for_nonexistent_session(self, client, test_user):
        token = _make_jwt(test_user.id, test_user.email)

        response = await client.get(
            "/api/chat/sessions/00000000-0000-0000-0000-000000000000/messages",
            headers={"Authorization": f"Bearer {token}"},
        )

        assert response.status_code == 404

    @pytest.mark.asyncio
    async def test_requires_auth(self, client):
        response = await client.get(
            "/api/chat/sessions/00000000-0000-0000-0000-000000000000/messages"
        )

        assert response.status_code == 401
