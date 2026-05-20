"""
Unit tests for MCP OAuth Manager.

Tests client registration deduplication and token cleanup on reconnect.

Mocking Strategy:
- Mock mcp_oauth_dao (no real DB)
"""

import pytest
from datetime import datetime, timezone
from unittest.mock import AsyncMock, patch

from melting.core.exceptions import ValidationException
from melting.core.mcp_oauth_manager import McpOAuthManager


@pytest.fixture
def manager():
    return McpOAuthManager()


def _make_client(**overrides):
    defaults = dict(
        client_id="mcp_cid_abc123",
        client_name="Claude",
        redirect_uris=["https://claude.ai/oauth/callback"],
        grant_types=["authorization_code", "refresh_token"],
        created_at=datetime(2025, 1, 1, tzinfo=timezone.utc),
    )
    defaults.update(overrides)
    return defaults


class TestRegisterClientDeduplication:
    """register_client returns existing client instead of creating duplicates."""

    @pytest.mark.asyncio
    async def test_returns_existing_client_with_same_name(self, manager):
        existing = _make_client()

        with patch("melting.core.mcp_oauth_manager.mcp_oauth_dao") as dao:
            dao.get_dynamic_client_by_name = AsyncMock(return_value=existing)

            result = await manager.register_client(
                client_name="Claude",
                redirect_uris=["https://claude.ai/oauth/callback"],
            )

        assert result["client_id"] == "mcp_cid_abc123"
        dao.create_client.assert_not_called()

    @pytest.mark.asyncio
    async def test_returns_stored_redirect_uris_not_caller_uris(self, manager):
        """Existing client's stored URIs are returned, ignoring caller-supplied URIs."""
        existing = _make_client(redirect_uris=["https://claude.ai/oauth/callback"])

        with patch("melting.core.mcp_oauth_manager.mcp_oauth_dao") as dao:
            dao.get_dynamic_client_by_name = AsyncMock(return_value=existing)

            result = await manager.register_client(
                client_name="Claude",
                redirect_uris=["https://attacker.com/steal"],
            )

        assert result["redirect_uris"] == ["https://claude.ai/oauth/callback"]
        dao.create_client.assert_not_called()

    @pytest.mark.asyncio
    async def test_creates_new_client_when_no_existing(self, manager):
        new_client = _make_client(client_id="mcp_cid_new123")

        with patch("melting.core.mcp_oauth_manager.mcp_oauth_dao") as dao:
            dao.get_dynamic_client_by_name = AsyncMock(return_value=None)
            dao.create_client = AsyncMock(return_value=new_client)

            result = await manager.register_client(
                client_name="NewClient",
                redirect_uris=["https://example.com/callback"],
            )

        dao.create_client.assert_called_once()
        assert result["client_name"] == "NewClient"

    @pytest.mark.asyncio
    async def test_rejects_missing_authorization_code_grant(self, manager):
        with pytest.raises(ValidationException, match="authorization_code"):
            await manager.register_client(
                client_name="Bad",
                redirect_uris=["https://example.com/callback"],
                grant_types=["client_credentials"],
            )


class TestIssueTokensRevokesStale:
    """_issue_tokens revokes old tokens before creating new ones."""

    @pytest.mark.asyncio
    async def test_revokes_existing_tokens_before_issuing(self, manager):
        with patch("melting.core.mcp_oauth_manager.mcp_oauth_dao") as dao:
            dao.revoke_tokens_for_client = AsyncMock(return_value=2)
            dao.create_token = AsyncMock(return_value={
                "id": "token-1",
                "client_id": "mcp_cid_abc",
                "user_id": "user-1",
            })

            result = await manager._issue_tokens(
                client_id="mcp_cid_abc",
                user_id="user-1",
                scope="mcp:read",
                resource=None,
            )

        # Revoke called before create
        dao.revoke_tokens_for_client.assert_called_once_with("user-1", "mcp_cid_abc")
        dao.create_token.assert_called_once()
        assert "access_token" in result
        assert "refresh_token" in result

    @pytest.mark.asyncio
    async def test_issues_tokens_even_when_no_stale_tokens(self, manager):
        with patch("melting.core.mcp_oauth_manager.mcp_oauth_dao") as dao:
            dao.revoke_tokens_for_client = AsyncMock(return_value=0)
            dao.create_token = AsyncMock(return_value={
                "id": "token-1",
                "client_id": "mcp_cid_abc",
                "user_id": "user-1",
            })

            result = await manager._issue_tokens(
                client_id="mcp_cid_abc",
                user_id="user-1",
                scope="mcp:read",
                resource=None,
            )

        assert "access_token" in result


class TestRefreshAccessToken:
    """refresh_access_token uses the atomic lookup-and-rotate DAO call."""

    @pytest.mark.asyncio
    async def test_returns_new_tokens_on_successful_rotation(self, manager):
        rotated = {
            "id": "token-1",
            "client_id": "mcp_cid_abc",
            "user_id": "user-1",
            "scope": "mcp:read mcp:write",
            "resource": None,
        }
        with patch("melting.core.mcp_oauth_manager.mcp_oauth_dao") as dao:
            dao.lookup_and_rotate_refresh_token = AsyncMock(return_value=rotated)

            result = await manager.refresh_access_token(
                refresh_token="rt_xyz",
                client_id="mcp_cid_abc",
            )

        dao.lookup_and_rotate_refresh_token.assert_called_once()
        kwargs = dao.lookup_and_rotate_refresh_token.call_args.kwargs
        assert kwargs["refresh_token"] == "rt_xyz"
        assert kwargs["expected_client_id"] == "mcp_cid_abc"
        assert kwargs["grace_period_seconds"] >= 60  # not the old 30s value
        assert "access_token" in result
        assert "refresh_token" in result
        assert result["scope"] == "mcp:read mcp:write"

    @pytest.mark.asyncio
    async def test_raises_validation_error_when_lookup_fails(self, manager):
        with patch("melting.core.mcp_oauth_manager.mcp_oauth_dao") as dao:
            dao.lookup_and_rotate_refresh_token = AsyncMock(return_value=None)
            dao.diagnose_refresh_token = AsyncMock(
                return_value={
                    "matched": "no_row",
                    "reason": "unknown_refresh_token",
                    "user_id": None,
                    "client_id": None,
                }
            )

            with pytest.raises(ValidationException, match="Invalid or expired"):
                await manager.refresh_access_token(
                    refresh_token="rt_bad",
                    client_id="mcp_cid_abc",
                )

        # Diagnostic was called so we get a structured log
        dao.diagnose_refresh_token.assert_called_once_with("rt_bad")

    @pytest.mark.asyncio
    async def test_refresh_failure_logs_user_id_at_warning(self, manager):
        """Failed refresh logs user_id at WARNING so per-user audits work."""
        with patch("melting.core.mcp_oauth_manager.mcp_oauth_dao") as dao, \
             patch("melting.core.mcp_oauth_manager.app_logger") as logger:
            dao.lookup_and_rotate_refresh_token = AsyncMock(return_value=None)
            dao.diagnose_refresh_token = AsyncMock(
                return_value={
                    "matched": "current",
                    "reason": "refresh_expired",
                    "user_id": "user-uuid-xyz",
                    "client_id": "mcp_cid_abc",
                }
            )

            with pytest.raises(ValidationException):
                await manager.refresh_access_token(
                    refresh_token="rt_bad",
                    client_id="mcp_cid_abc",
                )

        logger.warning.assert_called_once()
        msg = logger.warning.call_args.args[0]
        assert "OAuth refresh rejected" in msg
        assert "user-uuid-xyz" in msg
        assert "refresh_expired" in msg
