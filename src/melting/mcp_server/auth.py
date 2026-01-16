"""
MCP Server Authentication Helpers

Provides helpers for accessing authenticated user from JWTVerifier context.
OAuth 2.1 JWT authentication is handled by FastMCP's JWTVerifier.
This module provides scope enforcement and revocation checking via ScopeMiddleware.

For development/testing, set MCP_USER_ID environment variable to bypass OAuth.
"""

import os
from typing import List, Optional

from fastmcp import Context
from fastmcp.server.middleware import Middleware

from melting.core.exceptions import AuthenticationException
from melting.core.mcp_oauth_manager import mcp_oauth_manager

# Read-only tool name prefixes (tools that only read data)
READ_ONLY_PREFIXES = ("get_", "list_", "search_", "find_")

# Development mode: set MCP_USER_ID to bypass OAuth for testing
_dev_user_id = os.environ["MCP_USER_ID"] if "MCP_USER_ID" in os.environ else None


def get_user_id(ctx: Context) -> str:
    """
    Get user_id from MCP context (set by JWTVerifier).

    The JWTVerifier extracts claims from the JWT and makes them
    available via context. The 'sub' claim contains the user_id.

    For development, set MCP_USER_ID env var to bypass OAuth.

    Args:
        ctx: FastMCP context from tool function

    Returns:
        User ID from the JWT 'sub' claim or MCP_USER_ID env var

    Raises:
        AuthenticationException: If user_id not found in context
    """
    # Development mode: use MCP_USER_ID if set
    if _dev_user_id:
        return _dev_user_id

    if ctx is None:
        raise AuthenticationException("Context required for authentication")

    # JWTVerifier puts claims in context - user_id is in 'sub' claim
    # Try multiple ways to access it depending on FastMCP version
    user_id = None

    # Method 1: Direct claim access (FastMCP stores JWT claims in context)
    if hasattr(ctx, "get_claim") and callable(ctx.get_claim):
        user_id = ctx.get_claim("sub")

    # Method 2: State-based access (set by middleware)
    if not user_id and hasattr(ctx, "get_state") and callable(ctx.get_state):
        user_id = ctx.get_state("user_id")

    # Method 3: Auth info from JWTVerifier
    if not user_id and hasattr(ctx, "auth_info"):
        auth_info = ctx.auth_info
        if auth_info and isinstance(auth_info, dict):
            user_id = auth_info.get("sub")

    if not user_id:
        raise AuthenticationException("Not authenticated - user_id not found in context")

    return user_id


def get_scopes(ctx: Context) -> List[str]:
    """
    Get scopes from MCP context.

    Args:
        ctx: FastMCP context from tool function

    Returns:
        List of scope strings from the JWT
    """
    if ctx is None:
        return []

    scope_string = None

    # Method 1: Direct claim access
    if hasattr(ctx, "get_claim") and callable(ctx.get_claim):
        scope_string = ctx.get_claim("scope")

    # Method 2: State-based access
    if not scope_string and hasattr(ctx, "get_state") and callable(ctx.get_state):
        scopes = ctx.get_state("scopes")
        if isinstance(scopes, list):
            return scopes
        scope_string = scopes

    # Method 3: Auth info
    if not scope_string and hasattr(ctx, "auth_info"):
        auth_info = ctx.auth_info
        if auth_info and isinstance(auth_info, dict):
            scope_string = auth_info.get("scope")

    if scope_string:
        return scope_string.split() if isinstance(scope_string, str) else []

    return []


def _check_scope_for_tool(scopes: List[str], tool_name: str) -> bool:
    """Check if token scopes allow the requested tool."""
    if "mcp:write" in scopes:
        return True  # Write scope includes all operations
    if "mcp:read" in scopes:
        return tool_name.startswith(READ_ONLY_PREFIXES)
    return False


class ScopeMiddleware(Middleware):
    """
    Middleware that enforces scope-based access control and checks token revocation.

    JWTAuthProvider handles JWT signature and expiry validation.
    This middleware adds:
    - Token type validation (must be 'mcp_oauth')
    - Token revocation checking (via in-memory cache)
    - Scope-based tool access enforcement
    """

    async def on_call_tool(self, context, call_next):
        """Validate token type, revocation, and scope before tool execution."""
        # Extract claims from context (set by JWTAuthProvider)
        claims = self._get_claims(context)

        if not claims:
            raise AuthenticationException("Authentication required")

        # Validate token type (must be MCP OAuth token, not session JWT)
        if "token_type" not in claims:
            raise AuthenticationException("Token missing required 'token_type' claim")
        if claims["token_type"] != "mcp_oauth":  # noqa: S105
            raise AuthenticationException(
                "Invalid token type - use OAuth tokens from /api/mcp/token"
            )

        # Check revocation (jti is required for MCP OAuth tokens)
        if "jti" not in claims:
            raise AuthenticationException("Token missing required 'jti' claim")
        jti = claims["jti"]
        if mcp_oauth_manager.is_token_revoked(jti):
            raise AuthenticationException("Token has been revoked")

        # Get scopes for authorization
        # Scope is required in MCP OAuth tokens - fail if missing
        if "scope" not in claims:
            raise AuthenticationException("Token missing required 'scope' claim")
        scope_string = claims["scope"]
        scopes = scope_string.split() if scope_string else []

        # Get tool name for scope check
        tool_name = context.tool_name if hasattr(context, "tool_name") else ""

        # Enforce scope
        if tool_name and not _check_scope_for_tool(scopes, tool_name):
            scope_str = " ".join(scopes) if scopes else "(none)"
            raise AuthenticationException(
                f"Insufficient scope: '{scope_str}' does not permit '{tool_name}'"
            )

        # Store user_id and scopes in context for tools
        # 'sub' claim is required - contains user_id
        if "sub" not in claims:
            raise AuthenticationException("Token missing required 'sub' claim")
        user_id = claims["sub"]
        if context.fastmcp_context:
            context.fastmcp_context.set_state("user_id", user_id)
            context.fastmcp_context.set_state("scopes", scopes)

        # Execute tool
        return await call_next(context)

    def _get_claims(self, context) -> Optional[dict]:
        """Extract JWT claims from context."""
        # JWTAuthProvider should set claims in the context
        # Try different access patterns

        # Method 1: auth_info attribute
        if hasattr(context, "auth_info") and context.auth_info:
            return context.auth_info

        # Method 2: fastmcp_context with auth_info
        if context.fastmcp_context:
            if hasattr(context.fastmcp_context, "auth_info"):
                return context.fastmcp_context.auth_info

            # Method 3: JWT claims stored in state
            if hasattr(context.fastmcp_context, "get_state"):
                claims = context.fastmcp_context.get_state("jwt_claims")
                if claims:
                    return claims

        return None
