#!/bin/bash
# MCP Server launcher for Claude Desktop
# Loads .env file and starts the FastMCP server

cd "$(dirname "$0")/.."

# Load environment variables from .env
if [ -f .env ]; then
    set -a
    source .env
    set +a
fi

# Set PYTHONPATH
export PYTHONPATH="$PWD/src"

# Silence app logging (MCP uses stdout for JSON-RPC protocol)
export LOG_LEVEL=CRITICAL

# Run the MCP server
exec venv/bin/fastmcp run src/melting/mcp_server/server.py
