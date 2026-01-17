"""
MCP Application Instance

The FastMCP server instance. Imported by tools and server.
Separated to avoid circular imports.

Authentication: Uses FastMCP's JWTVerifier with OAuth 2.1 tokens.
Scope enforcement and revocation checking handled by ScopeMiddleware.
"""

import os

from fastmcp import FastMCP
from fastmcp.server.auth import JWTVerifier, RemoteAuthProvider

from melting.core.auth.auth_config import get_jwt_secret
from melting.mcp_server.auth import ScopeMiddleware


def _get_api_base_url() -> str:
    """Get the main API base URL for OAuth authorization server."""
    if "BASE_URL" in os.environ:
        return os.environ["BASE_URL"]
    # Dev fallback
    return "http://localhost:8000"


def _get_mcp_base_url() -> str:
    """Get the MCP server base URL (mounted at /mcp under main API)."""
    if "BASE_URL" in os.environ:
        return f"{os.environ['BASE_URL']}/mcp"
    # Dev fallback
    return "http://localhost:8000/mcp"


# Development mode: set MCP_USER_ID to bypass OAuth
_dev_mode = "MCP_USER_ID" in os.environ

if _dev_mode:
    # Dev mode: no auth, tools use MCP_USER_ID env var for user context
    mcp = FastMCP(
        name="melting",
        version="1.0.0",
    )
else:
    # Production: OAuth 2.1 with JWT tokens
    jwt_verifier = JWTVerifier(
        public_key=get_jwt_secret(),  # For HS256, this is the shared secret
        algorithm="HS256",
    )

    # Create RemoteAuthProvider that points clients to our OAuth server
    api_base_url = _get_api_base_url()  # Main API (authorization server)
    mcp_base_url = _get_mcp_base_url()  # This MCP server (protected resource)
    remote_auth = RemoteAuthProvider(
        token_verifier=jwt_verifier,
        authorization_servers=[api_base_url],
        base_url=mcp_base_url,  # Resource URL is this MCP server
        resource_name="melting",
    )

    # Create the MCP server with remote auth and scope middleware
    mcp = FastMCP(
        name="melting",
        version="1.0.0",
        auth=remote_auth,
        middleware=[ScopeMiddleware()],
    )


def get_mcp_http_app():
    """Get MCP HTTP app for mounting in FastAPI.

    Imports tools here to register them with the mcp instance.
    Done lazily to avoid circular imports at module load time.
    """
    # Import tools to register them with the mcp instance
    from melting.mcp_server.tools import (  # noqa: F401
        company_tools,
        contact_tools,
        job_tools,
        outreach_tools,
        sequence_tools,
        user_tools,
    )
    return mcp.http_app(path="/")
