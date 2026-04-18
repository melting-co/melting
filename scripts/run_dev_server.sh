#!/usr/bin/env bash
set -eo pipefail

# Run Development Server
# Starts backend, frontend, and optionally scraper + cloudflare tunnel.
# Auto-detects free ports so multiple worktrees can run simultaneously.
#
# Usage: ./scripts/run_dev_server.sh [options]
#   --backend-only   Skip frontend
#   --with-scraper   Also start scraper service
#   --with-tunnel    Start cloudflare tunnel + update Claude Desktop MCP config
#   --mcp-dev        Enable MCP dev mode (bypass OAuth with test user)
#   --port N         Force backend port (default: auto-detect from 8000)
#   --debug-logs     Enable debug logging
#   --no-reload      Disable hot reload

PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$PROJECT_ROOT"

# --- Parse args ---
BACKEND_ONLY="" WITH_SCRAPER="" WITH_TUNNEL="" MCP_DEV="" DEBUG_LOGS="" NO_RELOAD="" FORCED_PORT=""
while [[ $# -gt 0 ]]; do
    case $1 in
        --backend-only) BACKEND_ONLY=1; shift ;;
        --with-scraper) WITH_SCRAPER=1; shift ;;
        --with-tunnel)  WITH_TUNNEL=1; shift ;;
        --mcp-dev)      MCP_DEV=1; shift ;;
        --debug-logs)   DEBUG_LOGS=1; shift ;;
        --no-reload)    NO_RELOAD=1; shift ;;
        --port)         FORCED_PORT="$2"; shift 2 ;;
        *) echo "Unknown option: $1"; exit 1 ;;
    esac
done

# --- Helpers ---
find_free_port() {
    local port=$1
    while lsof -ti:"$port" &>/dev/null; do
        port=$((port + 1))
    done
    echo "$port"
}

BLUE='\033[0;34m' GREEN='\033[0;32m' YELLOW='\033[1;33m' RED='\033[0;31m' NC='\033[0m'
log() { echo -e "${1}${2}${NC}"; }

# --- Detect worktree / branch ---
BRANCH=$(git rev-parse --abbrev-ref HEAD 2>/dev/null || echo "unknown")
IS_WORKTREE=""
if [ -f "$PROJECT_ROOT/.git" ]; then
    IS_WORKTREE=1
fi

# --- Load .env ---
if [ -f .env ]; then
    set -a; source .env; set +a
fi

# --- Port allocation ---
if [ -n "$FORCED_PORT" ]; then
    BACKEND_PORT="$FORCED_PORT"
else
    BACKEND_PORT=$(find_free_port "${SERVER_PORT:-8000}")
fi
FRONTEND_PORT=$(find_free_port 5174)
SCRAPER_PORT=$(find_free_port 8001)

# Ensure scraper port doesn't collide with backend
if [ "$SCRAPER_PORT" -eq "$BACKEND_PORT" ]; then
    SCRAPER_PORT=$(find_free_port $((BACKEND_PORT + 1)))
fi

# Export for the backend process
export SERVER_PORT="$BACKEND_PORT"
export MAIN_APP_URL="http://localhost:$BACKEND_PORT"
export BASE_URL="http://localhost:$BACKEND_PORT"
export GMAIL_REDIRECT_URI="http://localhost:$BACKEND_PORT/api/gmail/callback"

if [ -n "$WITH_SCRAPER" ]; then
    export SCRAPER_SERVICE_URL="http://localhost:$SCRAPER_PORT"
fi

# --- Environment ---
export PYTHONPATH="${PYTHONPATH:+$PYTHONPATH:}$PROJECT_ROOT/src"
export LOG_LEVEL="${DEBUG_LOGS:+DEBUG}"
export LOG_LEVEL="${LOG_LEVEL:-INFO}"
export RELOAD="${NO_RELOAD:+false}"
export RELOAD="${RELOAD:-true}"

if [ -n "$MCP_DEV" ]; then
    export MCP_USER_ID="${MCP_USER_ID:-dev-user}"
fi

# --- Print banner ---
echo ""
log "$BLUE" "=== Melting Dev Server ==="
if [ -n "$IS_WORKTREE" ]; then
    log "$YELLOW" "Worktree: $BRANCH"
else
    log "$YELLOW" "Branch: $BRANCH"
fi
echo ""
log "$BLUE" "Backend:  http://localhost:$BACKEND_PORT"
if [ -z "$BACKEND_ONLY" ]; then
    log "$BLUE" "Frontend: http://localhost:$FRONTEND_PORT"
fi
if [ -n "$WITH_SCRAPER" ]; then
    log "$BLUE" "Scraper:  http://localhost:$SCRAPER_PORT"
fi
if [ -n "$MCP_DEV" ]; then
    log "$BLUE" "MCP:      http://localhost:$BACKEND_PORT/mcp (dev mode)"
fi
log "$BLUE" "Database: ${DB_NAME:-unknown}"
echo ""

# --- Cleanup ---
PIDS=()
cleanup() {
    log "$YELLOW" "\nShutting down..."
    for pid in "${PIDS[@]}"; do
        kill "$pid" 2>/dev/null || true
    done
    if [ -n "${TUNNEL_PID:-}" ]; then
        kill "$TUNNEL_PID" 2>/dev/null || true
    fi
    wait 2>/dev/null || true
    log "$GREEN" "Done"
}
trap cleanup EXIT INT TERM

# --- Activate venv ---
source venv/bin/activate
mkdir -p logs

# --- Start cloudflare tunnel (if requested) ---
if [ -n "$WITH_TUNNEL" ]; then
    TUNNEL_LOG="/tmp/cloudflared_mcp_${BRANCH//\//_}.log"
    log "$BLUE" "Starting cloudflare tunnel..."
    if ! command -v cloudflared &>/dev/null; then
        log "$RED" "cloudflared not found in PATH — skipping tunnel"
        WITH_TUNNEL=""
    else
    cloudflared tunnel --url "http://localhost:$BACKEND_PORT" > "$TUNNEL_LOG" 2>&1 &
    TUNNEL_PID=$!

    TUNNEL_URL=""
    for _ in {1..30}; do
        TUNNEL_URL=$(grep -o 'https://[^[:space:]]*\.trycloudflare\.com' "$TUNNEL_LOG" 2>/dev/null | head -1 || true)
        [ -n "$TUNNEL_URL" ] && break
        sleep 1
    done

    if [ -z "$TUNNEL_URL" ]; then
        log "$RED" "Failed to get tunnel URL"
        cat "$TUNNEL_LOG"
        exit 1
    fi

    log "$GREEN" "Tunnel: $TUNNEL_URL"

    # Update Claude Desktop config
    CLAUDE_CONFIG="$HOME/Library/Application Support/Claude/claude_desktop_config.json"
    MCP_URL="$TUNNEL_URL/mcp"
    python3 -c "
import json, os
config_path = '$CLAUDE_CONFIG'
config = json.load(open(config_path)) if os.path.exists(config_path) else {}
config.setdefault('mcpServers', {})
config['mcpServers']['melting'] = {'command': 'npx', 'args': ['mcp-remote', '$MCP_URL']}
json.dump(config, open(config_path, 'w'), indent=2)
print('   Updated Claude Desktop MCP config')
"
    log "$YELLOW" "Restart Claude Desktop to pick up the new tunnel URL."
    echo ""
    fi
fi

# --- Start scraper (if requested) ---
if [ -n "$WITH_SCRAPER" ]; then
    SCRAPER_DIR="$PROJECT_ROOT/services/scraper-v2"
    if [ -d "$SCRAPER_DIR" ]; then
        log "$BLUE" "Starting scraper on port $SCRAPER_PORT..."
        (
            cd "$SCRAPER_DIR"
            [ -f "../../.env" ] && { set -a; source "../../.env"; set +a; }
            [ -f ".env" ] && { set -a; source ".env"; set +a; }
            # Re-export keys the scraper .env may have overwritten
            [ -f "../../.env" ] && export OPENAI_API_KEY=$(grep "^OPENAI_API_KEY=" "../../.env" | cut -d'=' -f2-)
            if [ -d ".venv" ]; then source .venv/bin/activate
            elif [ -d "venv" ]; then source venv/bin/activate
            fi
            export PORT=$SCRAPER_PORT
            exec uvicorn src.app:app --host 0.0.0.0 --port "$PORT" --reload
        ) > logs/scraper.log 2>&1 &
        SCRAPER_PID=$!
        PIDS+=($SCRAPER_PID)
        sleep 2
        if kill -0 "$SCRAPER_PID" 2>/dev/null; then
            log "$GREEN" "Scraper started (PID: $SCRAPER_PID)"
        else
            log "$RED" "Scraper failed — check logs/scraper.log"
        fi
    else
        log "$YELLOW" "services/scraper-v2/ not found — skipping scraper"
    fi
fi

# --- Start backend ---
log "$BLUE" "Starting backend on port $BACKEND_PORT..."
> logs/server.log
python src/melting/api/servers/main.py > logs/server.log 2>&1 &
BACKEND_PID=$!
PIDS+=($BACKEND_PID)
sleep 2

if ! kill -0 "$BACKEND_PID" 2>/dev/null; then
    log "$RED" "Backend failed to start"
    tail -20 logs/server.log
    exit 1
fi
log "$GREEN" "Backend started (PID: $BACKEND_PID)"

# --- Start frontend ---
if [ -z "$BACKEND_ONLY" ] && [ -d "frontend" ]; then
    log "$BLUE" "Starting frontend on port $FRONTEND_PORT..."
    > logs/frontend.log
    (
        cd frontend
        [ ! -d "node_modules" ] && npm install --silent
        VITE_API_PORT="$BACKEND_PORT" VITE_DEV_PORT="$FRONTEND_PORT" npm run dev
    ) > logs/frontend.log 2>&1 &
    FE_PID=$!
    PIDS+=($FE_PID)
    sleep 3

    if kill -0 "$FE_PID" 2>/dev/null; then
        log "$GREEN" "Frontend started (PID: $FE_PID)"
    else
        log "$RED" "Frontend failed — check logs/frontend.log"
    fi
fi

# --- Ready ---
echo ""
log "$GREEN" "=== Ready ==="
if [ -z "$BACKEND_ONLY" ]; then
    log "$GREEN" "Open http://localhost:$FRONTEND_PORT"
fi
log "$BLUE" "Logs: tail -f logs/server.log logs/frontend.log${WITH_SCRAPER:+ logs/scraper.log}"
log "$BLUE" "Press Ctrl+C to stop"
echo ""

# Wait for backend
wait "$BACKEND_PID" 2>/dev/null || true
