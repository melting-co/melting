"""Unit tests for Extension WebSocket infrastructure.

Tests cover:
- Token extraction from query params and cookies
- Connection manager operations (connect, disconnect, is_connected)
- Command/response correlation ID matching
"""

import asyncio
import pytest
from unittest.mock import AsyncMock, MagicMock, patch

from melting.infra.extension_websocket import (
    ExtensionConnectionManager,
    _extract_session_token,
)



class TestTokenExtraction:
    """Tests for _extract_session_token function."""

    def test_extract_token_from_query_param(self):
        """Token in query parameter ?token=abc123 should be extracted."""
        mock_websocket = MagicMock()
        mock_websocket.scope = {"query_string": b"token=abc123"}
        mock_websocket.headers = {}

        token = _extract_session_token(mock_websocket)

        assert token == "abc123"

    def test_extract_token_from_query_param_url_encoded(self):
        """URL-encoded token should be decoded."""
        mock_websocket = MagicMock()
        mock_websocket.scope = {"query_string": b"token=abc%2B123%3D%3D"}
        mock_websocket.headers = {}

        token = _extract_session_token(mock_websocket)

        assert token == "abc+123=="

    def test_extract_token_from_cookie(self):
        """Token in session_id cookie should be extracted as fallback."""
        mock_websocket = MagicMock()
        mock_websocket.scope = {"query_string": b""}
        mock_websocket.headers = {"cookie": "session_id=xyz789; other=value"}

        token = _extract_session_token(mock_websocket)

        assert token == "xyz789"

    def test_query_param_takes_precedence_over_cookie(self):
        """Query parameter should be used even if cookie exists."""
        mock_websocket = MagicMock()
        mock_websocket.scope = {"query_string": b"token=from_query"}
        mock_websocket.headers = {"cookie": "session_id=from_cookie"}

        token = _extract_session_token(mock_websocket)

        assert token == "from_query"

    def test_no_token_returns_none(self):
        """No token in query or cookie should return None."""
        mock_websocket = MagicMock()
        mock_websocket.scope = {"query_string": b""}
        mock_websocket.headers = {}

        token = _extract_session_token(mock_websocket)

        assert token is None

    def test_empty_cookie_header_returns_none(self):
        """Empty cookie header should return None."""
        mock_websocket = MagicMock()
        mock_websocket.scope = {"query_string": b""}
        mock_websocket.headers = {"cookie": ""}

        token = _extract_session_token(mock_websocket)

        assert token is None

    def test_cookie_without_session_id_returns_none(self):
        """Cookie header without session_id should return None."""
        mock_websocket = MagicMock()
        mock_websocket.scope = {"query_string": b""}
        mock_websocket.headers = {"cookie": "other=value; another=thing"}

        token = _extract_session_token(mock_websocket)

        assert token is None



class TestConnectionManager:
    """Tests for ExtensionConnectionManager."""

    @pytest.mark.asyncio
    async def test_connect_registers_connection(self):
        """Calling connect() should register the user as connected."""
        manager = ExtensionConnectionManager()
        mock_ws = AsyncMock()

        await manager.connect("user-123", "test@example.com", mock_ws)

        assert manager.is_connected("user-123") is True

    @pytest.mark.asyncio
    async def test_disconnect_removes_connection(self):
        """Calling disconnect() should remove the user's connection."""
        manager = ExtensionConnectionManager()
        mock_ws = AsyncMock()

        await manager.connect("user-123", "test@example.com", mock_ws)
        await manager.disconnect("user-123")

        assert manager.is_connected("user-123") is False

    @pytest.mark.asyncio
    async def test_is_connected_false_for_unknown_user(self):
        """is_connected() should return False for users that never connected."""
        manager = ExtensionConnectionManager()

        assert manager.is_connected("unknown-user") is False

    @pytest.mark.asyncio
    async def test_connect_same_user_twice_closes_first_connection(self):
        """Connecting same user twice should close the first WebSocket."""
        manager = ExtensionConnectionManager()
        first_ws = AsyncMock()
        second_ws = AsyncMock()

        await manager.connect("user-123", "test@example.com", first_ws)
        await manager.connect("user-123", "test@example.com", second_ws)

        # First connection should have been closed
        first_ws.close.assert_called_once()

        # Second connection should be active
        conn = manager.get_connection("user-123")
        assert conn.websocket is second_ws

    @pytest.mark.asyncio
    async def test_get_connection_returns_none_for_unknown_user(self):
        """get_connection() should return None for unknown users."""
        manager = ExtensionConnectionManager()

        conn = manager.get_connection("unknown-user")

        assert conn is None

    @pytest.mark.asyncio
    async def test_disconnect_cancels_pending_requests(self):
        """Disconnecting should cancel any pending request futures."""
        manager = ExtensionConnectionManager()
        mock_ws = AsyncMock()

        await manager.connect("user-123", "test@example.com", mock_ws)

        # Add a pending request manually
        conn = manager.get_connection("user-123")
        future = asyncio.get_event_loop().create_future()
        from melting.infra.extension_websocket import PendingRequest
        conn.pending_requests["corr-123"] = PendingRequest(
            correlation_id="corr-123",
            future=future,
        )

        await manager.disconnect("user-123")

        assert future.cancelled()



class TestSendCommand:
    """Tests for send_command and correlation ID handling."""

    @pytest.mark.asyncio
    async def test_send_command_raises_if_not_connected(self):
        """send_command() should raise ValueError if user not connected."""
        manager = ExtensionConnectionManager()

        with pytest.raises(ValueError, match="No extension connected"):
            await manager.send_command("unknown-user", "navigate", {"url": "http://example.com"})

    @pytest.mark.asyncio
    async def test_send_command_sends_message_with_correlation_id(self):
        """send_command() should send message with unique correlation_id."""
        manager = ExtensionConnectionManager()
        mock_ws = AsyncMock()

        await manager.connect("user-123", "test@example.com", mock_ws)

        # Start send_command but don't await it (it will wait for response)
        async def send_and_respond():
            # Get the correlation_id from the sent message and respond
            send_task = asyncio.create_task(
                manager.send_command("user-123", "navigate", {"url": "http://example.com"}, timeout_seconds=1)
            )

            # Wait for the message to be sent
            await asyncio.sleep(0.01)

            # Check what was sent
            mock_ws.send_json.assert_called_once()
            sent_msg = mock_ws.send_json.call_args[0][0]

            assert sent_msg["type"] == "command"
            assert sent_msg["command"] == "navigate"
            assert sent_msg["payload"] == {"url": "http://example.com"}
            assert "correlation_id" in sent_msg

            # Simulate extension response
            manager.handle_response("user-123", sent_msg["correlation_id"], {"success": True})

            return await send_task

        result = await send_and_respond()
        assert result["success"] is True

    @pytest.mark.asyncio
    async def test_send_command_times_out(self):
        """send_command() should raise TimeoutError if no response."""
        manager = ExtensionConnectionManager()
        mock_ws = AsyncMock()

        await manager.connect("user-123", "test@example.com", mock_ws)

        with pytest.raises(TimeoutError, match="did not respond"):
            await manager.send_command(
                "user-123", "navigate", {"url": "http://example.com"}, timeout_seconds=0.1
            )

    @pytest.mark.asyncio
    async def test_send_command_raises_on_extension_error(self):
        """send_command() should raise RuntimeError if extension returns error."""
        manager = ExtensionConnectionManager()
        mock_ws = AsyncMock()

        await manager.connect("user-123", "test@example.com", mock_ws)

        async def send_and_fail():
            send_task = asyncio.create_task(
                manager.send_command("user-123", "navigate", {"url": "http://example.com"}, timeout_seconds=1)
            )
            await asyncio.sleep(0.01)

            sent_msg = mock_ws.send_json.call_args[0][0]
            manager.handle_response(
                "user-123",
                sent_msg["correlation_id"],
                {"success": False, "error": "Tab not found"},
            )

            return await send_task

        with pytest.raises(RuntimeError, match="Tab not found"):
            await send_and_fail()

    @pytest.mark.asyncio
    async def test_handle_response_unknown_correlation_id(self):
        """handle_response() should return False for unknown correlation_id."""
        manager = ExtensionConnectionManager()
        mock_ws = AsyncMock()

        await manager.connect("user-123", "test@example.com", mock_ws)

        result = manager.handle_response("user-123", "unknown-corr-id", {"success": True})

        assert result is False

    @pytest.mark.asyncio
    async def test_handle_response_unknown_user(self):
        """handle_response() should return False for unknown user."""
        manager = ExtensionConnectionManager()

        result = manager.handle_response("unknown-user", "some-corr-id", {"success": True})

        assert result is False



class TestHandlerRegistration:
    """Tests for message handler registration and dispatch."""

    def test_register_handler_stores_handler(self):
        """register_handler() should store the handler for the given message type."""
        manager = ExtensionConnectionManager()

        async def my_handler(user_id, data):
            return {"ok": True}

        manager.register_handler("check_draft", my_handler)

        assert manager._message_handlers["check_draft"] is my_handler

    def test_register_handler_overwrites_existing(self):
        """Registering a handler for an existing type should overwrite it."""
        manager = ExtensionConnectionManager()

        async def handler_a(user_id, data):
            pass

        async def handler_b(user_id, data):
            pass

        manager.register_handler("check_draft", handler_a)
        manager.register_handler("check_draft", handler_b)

        assert manager._message_handlers["check_draft"] is handler_b

    @pytest.mark.asyncio
    async def test_dispatch_message_calls_registered_handler(self):
        """_dispatch_message() should call the registered handler and return its result."""
        manager = ExtensionConnectionManager()

        async def my_handler(user_id, data):
            return {"type": "draft_result", "user": user_id, "url": data["url"]}

        manager.register_handler("check_draft", my_handler)

        result = await manager._dispatch_message("user-123", "check_draft", {"url": "http://example.com"})

        assert result == {"type": "draft_result", "user": "user-123", "url": "http://example.com"}

    @pytest.mark.asyncio
    async def test_dispatch_message_returns_none_for_unregistered_type(self):
        """_dispatch_message() should return None if no handler registered."""
        manager = ExtensionConnectionManager()

        result = await manager._dispatch_message("user-123", "unknown_type", {})

        assert result is None

    @pytest.mark.asyncio
    async def test_dispatch_message_handler_returning_none(self):
        """_dispatch_message() should return None when handler returns None."""
        manager = ExtensionConnectionManager()

        async def my_handler(user_id, data):
            return None

        manager.register_handler("form_submitted", my_handler)

        result = await manager._dispatch_message("user-123", "form_submitted", {"job_id": "j1"})

        assert result is None
