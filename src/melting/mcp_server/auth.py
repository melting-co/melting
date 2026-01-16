"""
MCP Server Authentication Middleware

Validates authentication and sets user_id in context.
Supports:
- API keys (mk_*) for both HTTP and stdio transport
- OAuth 2.1 JWT tokens for HTTP transport
"""

import os
from typing import List, Optional

from fastmcp import Context
from fastmcp.server.middleware import Middleware

from melting.core.dao.users_dao import users_dao
from melting.core.exceptions import AuthenticationException, ValidationException
from melting.core.mcp_oauth_manager import mcp_oauth_manager


# Cache for stdio transport (single user per server instance)
_cached_user_id: Optional[str] = None
_cached_scopes: Optional[List[str]] = None

# Read-only tool name prefixes
READ_ONLY_PREFIXES = ("get_", "list_", "search_", "find_")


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


def _is_api_key(token: str) -> bool:
    """Check if token is an MCP API key (starts with mk_)."""
    return token.startswith("mk_")


def _is_jwt(token: str) -> bool:
    """Check if token appears to be a JWT (3 dot-separated segments)."""
    return len(token.split(".")) == 3


def _check_scope_for_tool(scopes: List[str], tool_name: str) -> bool:
    """Check if token scopes allow the requested tool."""
    if "mcp:write" in scopes:
        return True  # Write scope includes all operations
    if "mcp:read" in scopes:
        return tool_name.startswith(READ_ONLY_PREFIXES)
    return False


class McpAuthMiddleware(Middleware):
    """
    Middleware that validates authentication and enforces scope.

    Supports two auth methods:
    - API keys (mk_*): Full access, validated against mcp_api_keys table
    - OAuth JWT tokens: Scope-based access, validated via mcp_oauth_manager

    And two transports:
    - HTTP transport: Bearer token from Authorization header
    - Stdio transport: MCP_API_KEY environment variable (API keys only)
    """

    async def on_call_tool(self, context, call_next):
        """Validate authentication and scope before tool execution."""
        global _cached_user_id, _cached_scopes

        token = None
        scopes = None

        # Try HTTP headers from fastmcp_context (for HTTP/SSE transport)
        if context.fastmcp_context and hasattr(context.fastmcp_context, "get_http_headers"):
            headers = context.fastmcp_context.get_http_headers()
            if headers and "authorization" in headers:
                auth_header = headers["authorization"]
                if auth_header.startswith("Bearer "):
                    token = auth_header[7:]

        # Fall back to environment variable (for stdio transport)
        if not token:
            token = os.environ.get("MCP_API_KEY")

        if not token:
            raise AuthenticationException("Authentication required")

        # Determine token type and validate
        if _is_api_key(token):
            # API key authentication - full access
            user_id = await users_dao.get_user_id_for_mcp_key(token)
            if not user_id:
                raise AuthenticationException("Invalid or revoked MCP API key")
            scopes = ["mcp:write"]  # API keys have full access

        elif _is_jwt(token):
            # OAuth JWT authentication - scope-based access
            try:
                payload = mcp_oauth_manager.validate_access_token(token)
            except ValidationException as e:
                raise AuthenticationException(str(e))

            user_id = payload["sub"]
            scope_string = payload["scope"]
            scopes = scope_string.split() if scope_string else []
            jti = payload["jti"]

            # Check revocation cache
            if mcp_oauth_manager.is_token_revoked(jti):
                raise AuthenticationException("Token has been revoked")

        else:
            raise AuthenticationException("Invalid authentication token format")

        # Cache for stdio transport
        _cached_user_id = user_id
        _cached_scopes = scopes

        # Get tool name for scope check
        tool_name = context.tool_name if hasattr(context, "tool_name") else ""

        # Enforce scope
        if tool_name and not _check_scope_for_tool(scopes, tool_name):
            scope_str = " ".join(scopes) if scopes else "(none)"
            raise AuthenticationException(
                f"Insufficient scope: '{scope_str}' does not permit '{tool_name}'"
            )

        # Store in context for tools
        if context.fastmcp_context:
            context.fastmcp_context.set_state("user_id", user_id)
            context.fastmcp_context.set_state("scopes", scopes)

        # Execute tool
        return await call_next(context)
