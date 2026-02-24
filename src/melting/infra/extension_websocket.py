"""
Browser Extension WebSocket Handler

Provides WebSocket infrastructure for the Melting browser extension to connect
and receive commands from the backend. Authentication uses the same session
cookie as the web app (no separate login required).

Architecture:
    MCP Tool → auto_apply_manager → extension_websocket → Extension

Protocol:
    Extension → Backend: { "type": "ready" }, { "type": "pong" }, { "type": "response", "correlation_id": "...", ... }
    Backend → Extension: { "type": "authenticated", "user_email": "..." }, { "type": "ping" }, { "type": "command", "correlation_id": "...", ... }

Close Codes:
    4001: Not authenticated - user needs to log in to melting.co
    4002: Session expired - user needs to log in again
"""

import asyncio
import uuid
from dataclasses import dataclass, field
from typing import Any, Dict, Optional

import jwt
from fastapi import WebSocket, WebSocketDisconnect

from melting.core.auth.auth_config import get_jwt_secret
from melting.core.dao import users_dao
from melting.infra.logging import app_logger

# WebSocket close codes
CLOSE_NOT_AUTHENTICATED = 4001
CLOSE_SESSION_EXPIRED = 4002

# Timeouts
COMMAND_TIMEOUT_SECONDS = 30
PING_INTERVAL_SECONDS = 30


@dataclass
class PendingRequest:
    """Tracks a pending request waiting for extension response."""

    correlation_id: str
    future: asyncio.Future = field(default_factory=lambda: asyncio.get_event_loop().create_future())
    created_at: float = field(default_factory=lambda: asyncio.get_event_loop().time())


@dataclass
class ExtensionConnection:
    """Represents a connected extension instance."""

    user_id: str
    user_email: str
    websocket: WebSocket
    pending_requests: Dict[str, PendingRequest] = field(default_factory=dict)


class ExtensionConnectionManager:
    """
    Manages WebSocket connections from browser extensions.

    Thread-safe connection management with:
    - User → WebSocket mapping
    - Correlation ID tracking for request/response
    - Ping/pong keepalive
    """

    def __init__(self):
        self._connections: Dict[str, ExtensionConnection] = {}
        self._lock = asyncio.Lock()

    async def connect(self, user_id: str, user_email: str, websocket: WebSocket) -> ExtensionConnection:
        """Register a new extension connection."""
        async with self._lock:
            # Close existing connection if any (only one extension per user)
            if user_id in self._connections:
                old_conn = self._connections[user_id]
                app_logger.info(f"Closing existing extension connection for user {user_email}")
                try:
                    await old_conn.websocket.close(code=1000, reason="New connection established")
                except Exception as e:
                    app_logger.debug(f"Error closing old connection for {user_email}: {e}")

            conn = ExtensionConnection(
                user_id=user_id,
                user_email=user_email,
                websocket=websocket,
            )
            self._connections[user_id] = conn
            app_logger.info(f"Extension connected for user {user_email}")
            return conn

    async def disconnect(self, user_id: str) -> None:
        """Remove an extension connection."""
        async with self._lock:
            if user_id in self._connections:
                conn = self._connections.pop(user_id)
                # Cancel any pending requests
                for pending in conn.pending_requests.values():
                    if not pending.future.done():
                        pending.future.cancel()
                app_logger.info(f"Extension disconnected for user {conn.user_email}")

    def is_connected(self, user_id: str) -> bool:
        """Check if a user has an active extension connection."""
        return user_id in self._connections

    def get_connection(self, user_id: str) -> Optional[ExtensionConnection]:
        """Get connection for a user if exists."""
        if user_id not in self._connections:
            return None
        return self._connections[user_id]

    async def send_command(
        self,
        user_id: str,
        command_type: str,
        payload: Dict[str, Any],
        timeout_seconds: float = COMMAND_TIMEOUT_SECONDS,
    ) -> Dict[str, Any]:
        """
        Send a command to the extension and wait for response.

        Args:
            user_id: Target user's ID
            command_type: Command type (e.g., "navigate", "fill_form")
            payload: Command payload
            timeout_seconds: Response timeout in seconds

        Returns:
            Response payload from extension

        Raises:
            ValueError: If user is not connected
            TimeoutError: If extension doesn't respond in time
            RuntimeError: If extension returns an error
        """
        conn = self.get_connection(user_id)
        if not conn:
            raise ValueError(f"No extension connected for user {user_id}")

        correlation_id = str(uuid.uuid4())
        pending = PendingRequest(correlation_id=correlation_id)

        try:
            conn.pending_requests[correlation_id] = pending

            # Send command
            message = {
                "type": "command",
                "correlation_id": correlation_id,
                "command": command_type,
                "payload": payload,
            }
            await conn.websocket.send_json(message)
            app_logger.debug(f"Sent command {command_type} to extension for user {conn.user_email}")

            # Wait for response
            response = await asyncio.wait_for(pending.future, timeout=timeout_seconds)

            # Check if extension reported failure
            if "success" in response and response["success"] is False:
                error_msg = response["error"] if "error" in response else "Extension command failed"
                raise RuntimeError(error_msg)

            return response

        except asyncio.TimeoutError:
            app_logger.warning(f"Extension command {command_type} timed out for user {conn.user_email}")
            raise TimeoutError(f"Extension did not respond to {command_type} within {timeout_seconds}s")

        finally:
            if correlation_id in conn.pending_requests:
                del conn.pending_requests[correlation_id]

    async def send_message_and_wait(
        self,
        user_id: str,
        message: Dict[str, Any],
        timeout_seconds: float = COMMAND_TIMEOUT_SECONDS,
    ) -> Dict[str, Any]:
        """
        Send a raw message to the extension and wait for response.

        Unlike send_command(), this sends the message dict as-is (no envelope wrapping).
        Reads correlation_id from the message dict and returns the raw response
        without raising on success: False.

        Args:
            user_id: Target user's ID
            message: Message dict (must include correlation_id)
            timeout_seconds: Response timeout in seconds

        Returns:
            Raw response dict from extension

        Raises:
            ValueError: If user is not connected
            asyncio.TimeoutError: If extension doesn't respond in time
        """
        conn = self.get_connection(user_id)
        if not conn:
            raise ValueError(f"No extension connected for user {user_id}")

        correlation_id = message["correlation_id"]
        pending = PendingRequest(correlation_id=correlation_id)

        try:
            conn.pending_requests[correlation_id] = pending

            await conn.websocket.send_json(message)
            app_logger.debug(f"Sent {message.get('type')} to extension for user {user_id}")

            return await asyncio.wait_for(pending.future, timeout=timeout_seconds)

        finally:
            conn.pending_requests.pop(correlation_id, None)

    def handle_response(self, user_id: str, correlation_id: str, response: Dict[str, Any]) -> bool:
        """
        Handle a response from the extension.

        Returns True if the response was matched to a pending request.
        """
        conn = self.get_connection(user_id)
        if not conn:
            return False

        if correlation_id not in conn.pending_requests:
            app_logger.warning(f"Received response for unknown correlation_id: {correlation_id}")
            return False

        pending = conn.pending_requests[correlation_id]
        if not pending.future.done():
            pending.future.set_result(response)
        return True


# Global connection manager instance
extension_manager = ExtensionConnectionManager()


def _extract_session_token(websocket: WebSocket) -> Optional[str]:
    """
    Extract session token from WebSocket request.

    Checks in order:
    1. Query parameter 'token' (for Chrome extension which can't send cookies)
    2. Cookie 'session_id' (for direct browser connections)
    """
    from urllib.parse import unquote

    # Check query parameter first (extension uses this)
    query_string_bytes = websocket.scope["query_string"] if "query_string" in websocket.scope else b""
    query_string = query_string_bytes.decode()
    if query_string:
        params = {}
        for param in query_string.split("&"):
            if "=" in param:
                key, value = param.split("=", 1)
                params[key] = value
        if "token" in params:
            return unquote(params["token"])

    # Fall back to cookie
    if "cookie" not in websocket.headers:
        return None

    cookie_header = websocket.headers["cookie"]
    if not cookie_header:
        return None

    cookies = {}
    for cookie in cookie_header.split("; "):
        if "=" in cookie:
            key, value = cookie.split("=", 1)
            cookies[key] = value

    if "session_id" not in cookies:
        return None
    return cookies["session_id"]


async def _validate_session(token: str) -> Optional[Dict[str, Any]]:
    """
    Validate session token and return user info.

    Returns dict with user_id, email on success, None on failure.
    """
    try:
        # Validate JWT structure
        if not token or len(token.split(".")) != 3:
            return None

        # Decode JWT
        payload = jwt.decode(token, get_jwt_secret(), algorithms=["HS256"])

        # Validate required fields
        if "user_id" not in payload or "email" not in payload:
            app_logger.warning("JWT missing required fields")
            return None

        user_id = payload["user_id"]
        email = payload["email"]

        # Verify user exists in database
        user = await users_dao.get_by_id(user_id)
        if not user:
            app_logger.warning(f"User {user_id} not found in database")
            return None

        return {"user_id": user_id, "email": email}

    except jwt.ExpiredSignatureError:
        app_logger.warning("Extension WebSocket: session expired")
        return None
    except jwt.InvalidTokenError as e:
        app_logger.warning(f"Extension WebSocket: invalid token - {e}")
        return None
    except Exception as e:
        app_logger.error(f"Extension WebSocket: validation error - {e}")
        return None


async def _run_ping_loop(websocket: WebSocket, user_id: str) -> None:
    """Send periodic ping messages to keep connection alive."""
    try:
        while True:
            await asyncio.sleep(PING_INTERVAL_SECONDS)
            await websocket.send_json({"type": "ping"})
    except WebSocketDisconnect:
        app_logger.debug(f"Ping loop ended for user {user_id}: WebSocket disconnected")
    except asyncio.CancelledError:
        app_logger.debug(f"Ping loop cancelled for user {user_id}")
    except Exception as e:
        app_logger.debug(f"Ping loop ended for user {user_id}: {e}")


async def extension_websocket_handler(websocket: WebSocket) -> None:
    """
    WebSocket endpoint handler for browser extension connections.

    Authentication flow:
    1. Extract session cookie from request headers
    2. Validate JWT (same as web app auth)
    3. Accept connection, send { type: "authenticated", user_email }
    4. Handle messages and ping/pong

    Close codes:
    - 4001: Not authenticated
    - 4002: Session expired
    """
    # Extract session token (from query param or cookie)
    token = _extract_session_token(websocket)
    if not token:
        app_logger.warning("Extension WebSocket: no session token")
        await websocket.close(code=CLOSE_NOT_AUTHENTICATED, reason="Not authenticated")
        return

    # Validate session
    user_info = await _validate_session(token)
    if not user_info:
        await websocket.close(code=CLOSE_NOT_AUTHENTICATED, reason="Invalid session")
        return

    user_id = user_info["user_id"]
    user_email = user_info["email"]

    # Accept connection
    await websocket.accept()

    # Register connection
    await extension_manager.connect(user_id, user_email, websocket)

    # Send authenticated message
    await websocket.send_json({
        "type": "authenticated",
        "user_email": user_email,
    })

    # Start ping loop
    ping_task = asyncio.create_task(_run_ping_loop(websocket, user_id))

    try:
        while True:
            # Receive message
            data = await websocket.receive_json()

            if "type" not in data:
                app_logger.debug("Extension sent message without type field")
                continue

            msg_type = data["type"]

            if msg_type == "ready":
                app_logger.info(f"Extension ready for user {user_email}")

            elif msg_type == "pong":
                # Keepalive response, no action needed
                pass

            elif msg_type == "response":
                # Response to a command we sent
                if "correlation_id" in data:
                    extension_manager.handle_response(user_id, data["correlation_id"], data)

            elif msg_type in ("form_structure", "fill_result", "submit_result"):
                # Auto-apply response — route via correlation ID
                if correlation_id := data.get("correlation_id"):
                    extension_manager.handle_response(user_id, correlation_id, data)

            elif msg_type == "form_submitted":
                from melting.core.auto_apply_manager import auto_apply_manager

                job_id = data.get("job_id")
                correlation_id = data.get("correlation_id")
                if job_id:
                    await auto_apply_manager.mark_submitted_from_extension(
                        user_id=user_id,
                        job_id=job_id,
                    )
                    app_logger.info(f"Manual mark-as-applied for job {job_id} by user {user_email}")
                if correlation_id:
                    await websocket.send_json({
                        "type": "form_submitted_result",
                        "correlation_id": correlation_id,
                        "success": True,
                    })

            elif msg_type == "check_draft":
                # Extension checking for saved draft at a URL
                # Import here to avoid circular imports
                from melting.core.auto_apply_manager import auto_apply_manager

                url = data.get("url")
                original_url = data.get("original_url")
                correlation_id = data.get("correlation_id")

                draft = await auto_apply_manager.get_draft_for_url(user_id, url)
                # Fallback: try original URL if redirect changed the URL
                if not draft and original_url:
                    draft = await auto_apply_manager.get_draft_for_url(user_id, original_url)

                await websocket.send_json({
                    "type": "draft_result",
                    "correlation_id": correlation_id,
                    "has_draft": draft is not None,
                    "draft": draft,
                })

            else:
                app_logger.debug(f"Extension sent unknown message type: {msg_type}")

    except WebSocketDisconnect:
        app_logger.info(f"Extension WebSocket disconnected for user {user_email}")

    except Exception as e:
        app_logger.error(f"Extension WebSocket error for user {user_email}: {e}")

    finally:
        ping_task.cancel()
        await extension_manager.disconnect(user_id)


# Convenience functions for external use
def is_connected(user_id: str) -> bool:
    """Check if a user has an active extension connection."""
    return extension_manager.is_connected(user_id)


async def send_command(
    user_id: str,
    command_type: str,
    payload: Dict[str, Any],
    timeout_seconds: float = COMMAND_TIMEOUT_SECONDS,
) -> Dict[str, Any]:
    """
    Send a command to the user's extension and wait for response.

    Args:
        user_id: Target user's ID
        command_type: Command type (e.g., "navigate", "fill_form")
        payload: Command payload
        timeout_seconds: Response timeout in seconds

    Returns:
        Response payload from extension

    Raises:
        ValueError: If user is not connected
        TimeoutError: If extension doesn't respond in time
        RuntimeError: If extension returns an error
    """
    return await extension_manager.send_command(user_id, command_type, payload, timeout_seconds)
