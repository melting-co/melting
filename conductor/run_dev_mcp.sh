#!/bin/bash
# Conductor wrapper — starts full dev stack with MCP tunnel.
# Delegates to run_dev_server.sh which handles ports, scraper, and tunnel.

set -e
cd "$(dirname "${BASH_SOURCE[0]}")/.."

# Pass Conductor's dynamic port if available
PORT_FLAG=""
if [ -n "${CONDUCTOR_PORT:-}" ]; then
    PORT_FLAG="--port $CONDUCTOR_PORT"
fi

exec ./scripts/run_dev_server.sh --with-scraper --with-tunnel --mcp-dev $PORT_FLAG
