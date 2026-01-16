"""
MCP Application Instance

The FastMCP server instance. Imported by tools and server.
Separated to avoid circular imports.
"""

from fastmcp import FastMCP

from melting.mcp_server.auth import McpAuthMiddleware

# Create the MCP server with auth middleware
mcp = FastMCP(
    name="melting",
    version="1.0.0",
    middleware=[McpAuthMiddleware()],
)
