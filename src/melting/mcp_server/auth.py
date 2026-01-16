"""
MCP Server Authentication Middleware

Validates MCP API keys and sets user_id in context.
Supports both HTTP transport (Authorization header) and stdio transport (env var).
"""

import os

from fastmcp import Context
from fastmcp.server.middleware import Middleware

from melting.core.dao.users_dao import users_dao
from melting.core.exceptions import AuthenticationException


# Cache for stdio transport (single user per server instance)
_cached_user_id: str | None = None


def get_user_id(ctx: Context = None) -> str:
    """
    Get user_id from MCP context (set by auth middleware).

    Use this in tool functions to get the authenticated user.
    Falls back to cached user_id for stdio transport.

    Raises:
        AuthenticationException: If user_id not found
    """
    # Try context state first (only if ctx is an actual Context with get_state method)
    if ctx and hasattr(ctx, "get_state") and callable(getattr(ctx, "get_state")):
        user_id = ctx.get_state("user_id")
        if user_id:
            return user_id

    # Fall back to cached user_id (for stdio transport)
    if _cached_user_id:
        return _cached_user_id

    raise AuthenticationException("Not authenticated")


class McpAuthMiddleware(Middleware):
    """
    Middleware that validates MCP API keys and logs tool calls.

    Supports two auth modes:
    - HTTP transport: Bearer token from Authorization header
    - Stdio transport: MCP_API_KEY environment variable

    Validates against mcp_api_keys table, stores user_id in context.
    """

    async def on_call_tool(self, context, call_next):
        """Validate MCP API key before tool execution."""
        try:
            api_key = None

            # Try HTTP headers from fastmcp_context (for HTTP/SSE transport)
            if context.fastmcp_context and hasattr(context.fastmcp_context, "get_http_headers"):
                headers = context.fastmcp_context.get_http_headers()
                if headers and "authorization" in headers:
                    auth_header = headers["authorization"]
                    if auth_header.startswith("Bearer "):
                        api_key = auth_header[7:]

            # Fall back to environment variable (for stdio transport)
            if not api_key:
                api_key = os.environ.get("MCP_API_KEY")

            if not api_key:
                raise AuthenticationException("MCP API key required")

            # Validate key and get user_id
            global _cached_user_id
            user_id = await users_dao.get_user_id_for_mcp_key(api_key)

            if not user_id:
                raise AuthenticationException("Invalid or revoked MCP API key")

            # Cache user_id for stdio transport (single user per server instance)
            _cached_user_id = user_id

            # Also store in context for tools (if fastmcp_context available)
            if context.fastmcp_context:
                context.fastmcp_context.set_state("user_id", user_id)

            # Execute tool (must pass context to call_next)
            return await call_next(context)

        except Exception:
            raise
