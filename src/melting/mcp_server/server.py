"""
Melting MCP Server

Entry point that imports the mcp instance and registers all tools.
"""

# Import mcp instance from app (avoids circular imports)
from melting.mcp_server.app import mcp  # noqa: F401
from melting.mcp_server.tools import (  # noqa: F401
    company_tools,
    contact_tools,
    job_tools,
    outreach_tools,
    sequence_tools,
    user_tools,
)
