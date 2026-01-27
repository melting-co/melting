"""
MCP Application Instance

The FastMCP server instance. Imported by tools and server.
Separated to avoid circular imports.

Authentication: Uses FastMCP's JWTVerifier + RemoteAuthProvider with OAuth 2.1 tokens.
"""

import os

from fastmcp import FastMCP
from fastmcp.server.auth import JWTVerifier, RemoteAuthProvider

from melting.core.auth.auth_config import get_jwt_secret


def _get_api_base_url() -> str:
    """Get the main API base URL for OAuth authorization server."""
    if "BASE_URL" in os.environ:
        return os.environ["BASE_URL"]
    # Dev fallback
    return "http://localhost:8000"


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
    # base_url is where the well-known metadata is served (main API, not /mcp)
    # The resource field in the metadata already points to /mcp
    api_base_url = _get_api_base_url()  # Main API (authorization server + metadata)
    remote_auth = RemoteAuthProvider(
        token_verifier=jwt_verifier,
        authorization_servers=[api_base_url],
        base_url=api_base_url,  # Where /.well-known/oauth-protected-resource is served
        resource_name="melting",
    )

    # Create the MCP server with remote auth
    mcp = FastMCP(
        name="melting",
        version="1.0.0",
        auth=remote_auth,
    )


def get_mcp_http_app():
    """Get MCP HTTP app for mounting in FastAPI.

    Imports tools and resources here to register them with the mcp instance.
    Done lazily to avoid circular imports at module load time.
    """
    # Import tools to register them with the mcp instance
    from melting.mcp_server.tools import (  # noqa: F401
        company_tools,
        contact_tools,
        job_tools,
        outreach_tools,
        sequence_tools,
        signal_tools,
        user_tools,
    )


    # Resources kept but not registered - tools provide same functionality     
    # Import resources to register them with the mcp instance
    # from melting.mcp_server.resources import (  # noqa: F401
    #     company_resources,
    #     contact_resources,
    #     job_resources,
    #     outreach_resources,
    #     user_resources,
    # )

    # Import prompts to register them with the mcp instance
    from melting.mcp_server.prompts import workflow_prompts  # noqa: F401

    return mcp.http_app(path="/")
