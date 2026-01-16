"""
Melting MCP Server

Entry point that imports the mcp instance and registers all tools.
"""

# Import mcp instance from app (avoids circular imports)
from melting.mcp_server.app import mcp  # noqa: F401

# Import tools to register them with the server
from melting.mcp_server.tools import company_tools  # noqa: F401
from melting.mcp_server.tools import contact_tools  # noqa: F401
from melting.mcp_server.tools import job_tools  # noqa: F401
from melting.mcp_server.tools import outreach_tools  # noqa: F401
from melting.mcp_server.tools import sequence_tools  # noqa: F401
from melting.mcp_server.tools import user_tools  # noqa: F401
