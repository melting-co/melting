"""
MCP Server Authentication Helpers

Provides helpers for accessing authenticated user from FastMCP's auth system.
OAuth 2.1 JWT authentication is handled by FastMCP's JWTVerifier + RemoteAuthProvider.

For development/testing, set MCP_USER_ID environment variable to bypass OAuth.
"""

import os
from typing import List

from fastmcp import Context
from fastmcp.server.dependencies import get_access_token

from melting.core.exceptions import AuthenticationException, AuthorizationException
from melting.core.user_manager import user_manager

# Read-only tool name prefixes (tools that only read data)
READ_ONLY_PREFIXES = ("get_", "list_", "search_", "find_")

# Development mode: set MCP_USER_ID to bypass OAuth for testing
_dev_user_id = os.environ.get("MCP_USER_ID")


def get_current_user_id() -> str:
    """
    Dependency for injecting user_id into MCP tools.

    Use with Depends() to hide user_id from LLM tool schema:
        user_id: str = Depends(get_current_user_id)

    For development, set MCP_USER_ID env var to bypass OAuth.

    Returns:
        User ID from the JWT 'sub' claim or MCP_USER_ID env var

    Raises:
        AuthenticationException: If not authenticated or user_id not in token
    """
    if _dev_user_id:
        return _dev_user_id

    token = get_access_token()
    if token is None:
        raise AuthenticationException("Not authenticated - no access token")

    user_id = token.claims.get("sub")
    if not user_id:
        raise AuthenticationException("Not authenticated - no user_id in token")

    return user_id


async def require_admin_user_id() -> str:
    """
    Dependency for admin-only MCP tools.

    Use with Depends() to restrict tools to admin users:
        user_id: str = Depends(require_admin_user_id)

    Looks up the user record via user_manager to verify is_admin flag.

    Returns:
        User ID if the user is an admin

    Raises:
        AuthenticationException: If not authenticated
        AuthorizationException: If user is not an admin
    """
    user_id = get_current_user_id()

    # In dev mode, skip admin check (MCP_USER_ID is trusted)
    if _dev_user_id:
        return user_id

    if not await user_manager.is_admin(user_id):
        raise AuthorizationException("Admin access required")

    return user_id


def get_user_id(ctx: Context) -> str:
    """
    Get user_id from FastMCP's access token.

    Uses FastMCP's get_access_token() to get the verified JWT token,
    then extracts the 'sub' claim which contains the user_id.

    For development, set MCP_USER_ID env var to bypass OAuth.

    Args:
        ctx: FastMCP context from tool function (kept for API compatibility)

    Returns:
        User ID from the JWT 'sub' claim or MCP_USER_ID env var

    Raises:
        AuthenticationException: If not authenticated or user_id not in token
    """
    # Development mode: use MCP_USER_ID if set
    if _dev_user_id:
        return _dev_user_id

    # Get access token using FastMCP's proper method
    token = get_access_token()

    if token is None:
        raise AuthenticationException("Not authenticated - no access token")

    # Get user_id from 'sub' claim (standard JWT subject)
    user_id = token.claims.get("sub")

    if not user_id:
        raise AuthenticationException("Not authenticated - no user_id in token")

    return user_id


def get_scopes(ctx: Context) -> List[str]:
    """
    Get scopes from FastMCP's access token.

    Args:
        ctx: FastMCP context from tool function (kept for API compatibility)

    Returns:
        List of scope strings from the token
    """
    token = get_access_token()
    if token is None:
        return []
    return list(token.scopes) if token.scopes else []


def _check_scope_for_tool(scopes: List[str], tool_name: str) -> bool:
    """Check if token scopes allow the requested tool."""
    if "mcp:write" in scopes:
        return True  # Write scope includes all operations
    if "mcp:read" in scopes:
        return tool_name.startswith(READ_ONLY_PREFIXES)
    return False


# Note: ScopeMiddleware has been removed.
# FastMCP's JWTVerifier + RemoteAuthProvider handles token validation.
# Scope enforcement can be added back as middleware if needed.
