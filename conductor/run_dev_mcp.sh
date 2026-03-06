#!/bin/bash
# Run Dev Server with MCP Dev Mode + Cloudflare Tunnel
# - Starts cloudflared tunnel to expose local MCP server
# - Updates Claude Desktop config with tunnel URL
# - Runs the dev server with MCP dev mode

set -e

cd "$(dirname "${BASH_SOURCE[0]}")/.."

# Use Conductor's port if available, otherwise default to 8000
export SERVER_PORT="${CONDUCTOR_PORT:-8000}"

# Set URLs for dynamic port support
export MAIN_APP_URL="http://localhost:$SERVER_PORT"
export BASE_URL="http://localhost:$SERVER_PORT"
export GMAIL_REDIRECT_URI="http://localhost:$SERVER_PORT/api/gmail/callback"

CLAUDE_CONFIG="$HOME/Library/Application Support/Claude/claude_desktop_config.json"
TUNNEL_LOG="/tmp/cloudflared_mcp_${CONDUCTOR_WORKSPACE_NAME:-default}.log"

cleanup() {
    echo ""
    echo "Shutting down services..."
    if [ -n "$SCRAPER_PID" ] && kill -0 $SCRAPER_PID 2>/dev/null; then
        kill $SCRAPER_PID 2>/dev/null
    fi
    if [ -n "$TUNNEL_PID" ] && kill -0 $TUNNEL_PID 2>/dev/null; then
        kill $TUNNEL_PID 2>/dev/null
    fi
}
trap cleanup EXIT INT TERM

# Start cloudflared tunnel
echo "Starting Cloudflare tunnel on port $SERVER_PORT..."
cloudflared tunnel --url http://localhost:$SERVER_PORT > "$TUNNEL_LOG" 2>&1 &
TUNNEL_PID=$!

# Wait for tunnel URL (with timeout)
echo "Waiting for tunnel URL..."
TUNNEL_URL=""
for i in {1..30}; do
    TUNNEL_URL=$(grep -o 'https://[^[:space:]]*\.trycloudflare\.com' "$TUNNEL_LOG" 2>/dev/null | head -1)
    if [ -n "$TUNNEL_URL" ]; then
        break
    fi
    sleep 1
done

if [ -z "$TUNNEL_URL" ]; then
    echo "ERROR: Failed to get tunnel URL"
    cat "$TUNNEL_LOG"
    exit 1
fi

echo "Tunnel URL: $TUNNEL_URL"

# Update Claude Desktop config
MCP_URL="$TUNNEL_URL/mcp"
echo "Updating Claude Desktop config..."

mkdir -p "$(dirname "$CLAUDE_CONFIG")"
python3 -c "
import json
import os

config_path = '$CLAUDE_CONFIG'

# Load existing config or create new
if os.path.exists(config_path):
    with open(config_path, 'r') as f:
        config = json.load(f)
else:
    config = {}

if 'mcpServers' not in config:
    config['mcpServers'] = {}

# Use mcp-remote to connect to HTTP MCP server
config['mcpServers']['melting'] = {
    'command': 'npx',
    'args': ['mcp-remote', '$MCP_URL']
}

with open(config_path, 'w') as f:
    json.dump(config, f, indent=2)
print('   Updated melting MCP server config')
"

echo "MCP URL: $MCP_URL"
echo ""
echo "Restart Claude Desktop to pick up the new config."
echo ""

# Start scraper service
SCRAPER_DIR="$(pwd)/services/scraper-v2"
if [ -d "$SCRAPER_DIR" ]; then
    echo "Starting scraper service..."
    mkdir -p logs

    # Source .env files for scraper
    (
        cd "$SCRAPER_DIR"

        # Source main .env
        if [ -f "../../.env" ]; then
            set -a
            source "../../.env"
            set +a
        fi

        # Source scraper .env
        if [ -f ".env" ]; then
            set -a
            source ".env"
            set +a
        fi

        # Re-export main .env keys that scraper .env might have overwritten
        if [ -f "../../.env" ]; then
            export OPENAI_API_KEY=$(grep "^OPENAI_API_KEY=" "../../.env" | cut -d'=' -f2-)
        fi

        # Activate scraper venv (try both uv and standard venv)
        if [ -d ".venv" ]; then
            source .venv/bin/activate
        elif [ -d "venv" ]; then
            source venv/bin/activate
        fi

        export PORT=8001
        uvicorn src.app:app --host 0.0.0.0 --port $PORT --reload
    ) > logs/scraper.log 2>&1 &
    SCRAPER_PID=$!

    sleep 2
    if kill -0 $SCRAPER_PID 2>/dev/null; then
        echo "Scraper started (PID: $SCRAPER_PID) - http://localhost:8001"
    else
        echo "WARNING: Scraper failed to start. Check logs/scraper.log"
    fi
    echo ""
fi

# Start dev server (backend + frontend)
./scripts/run_dev_server.sh --mcp-dev
