#!/bin/bash

# Run Development Server
# Starts both the Melting FastAPI backend and Vite frontend dev server
#
# Usage: ./scripts/run_dev_server.sh [--backend-only] [--debug-logs] [--no-reload]
#
# Development: Two servers with hot reload
#   - Backend:  http://localhost:8000 (API)
#   - Frontend: http://localhost:5174 (Vite dev server, proxies /api to backend)
#
# Production: Run `npm run build` in frontend/, backend serves static files

set -e

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

print_color() {
    echo -e "${1}${2}${NC}"
}

# Parse command line arguments
DEBUG_LOGS=""
NO_RELOAD=""
BACKEND_ONLY=""
MCP_DEV_MODE=""
while [[ $# -gt 0 ]]; do
    case $1 in
        --debug-logs)
            DEBUG_LOGS="true"
            shift
            ;;
        --no-reload)
            NO_RELOAD="true"
            shift
            ;;
        --backend-only)
            BACKEND_ONLY="true"
            shift
            ;;
        --mcp-dev)
            MCP_DEV_MODE="true"
            shift
            ;;
        *)
            echo "Unknown option: $1"
            echo "Usage: $0 [--backend-only] [--debug-logs] [--no-reload] [--mcp-dev]"
            echo "  --backend-only  Only start backend (no frontend)"
            echo "  --debug-logs    Enable debug logging"
            echo "  --no-reload     Disable auto-reload on code changes"
            echo "  --mcp-dev       Enable MCP dev mode (bypass OAuth with test user)"
            exit 1
            ;;
    esac
done

# Get project root directory
PROJECT_ROOT="$( cd "$( dirname "${BASH_SOURCE[0]}" )/.." && pwd )"
cd "$PROJECT_ROOT"

print_color $BLUE "=== Starting Melting Development Server ==="

# Load environment variables
if [ -f .env ]; then
    set -a
    source .env
    set +a
fi

# Check that we're using the expected database
if [ "$DB_NAME" != "melting_v2_db" ]; then
    print_color $YELLOW "WARNING: DB_NAME is set to '$DB_NAME', expected 'melting_v2_db'"
    print_color $YELLOW "Update your .env file if needed:"
    print_color $YELLOW "  DB_NAME=melting_v2_db"
    echo ""
    read -p "Continue anyway? (y/N) " -n 1 -r
    echo
    if [[ ! $REPLY =~ ^[Yy]$ ]]; then
        exit 1
    fi
fi

# Kill any existing processes on ports 8000 and 5174
if command -v lsof &> /dev/null; then
    for port in 8000 5174; do
        if port_pids=$(lsof -ti:$port 2>/dev/null); then
            print_color $YELLOW "Killing existing processes on port $port"
            echo "$port_pids" | xargs kill -9 2>/dev/null
        fi
    done
    sleep 1
fi

# Create logs directory if it doesn't exist
mkdir -p logs

# Clear old log files
> logs/server.log
> logs/frontend.log

# Set environment variables
export PYTHONPATH="${PYTHONPATH:+$PYTHONPATH:}$(pwd)/src"

# Server configuration
HOST="${SERVER_HOST:-0.0.0.0}"
PORT="${SERVER_PORT:-8000}"
FRONTEND_PORT="5174"

if [ -n "$DEBUG_LOGS" ]; then
    export LOG_LEVEL="DEBUG"
    print_color $YELLOW "Debug logging enabled"
else
    export LOG_LEVEL="INFO"
fi

if [ -n "$NO_RELOAD" ]; then
    export RELOAD="false"
    print_color $YELLOW "Auto-reload disabled"
else
    export RELOAD="true"
    print_color $YELLOW "Hot reload enabled"
fi

if [ -n "$MCP_DEV_MODE" ]; then
    export MCP_USER_ID="${MCP_USER_ID:-dev-user}"
    print_color $YELLOW "MCP dev mode enabled (user: $MCP_USER_ID)"
fi

echo ""
print_color $BLUE "Backend:  http://localhost:$PORT (API)"
print_color $BLUE "API docs: http://localhost:$PORT/docs"
if [ -n "$MCP_DEV_MODE" ]; then
    print_color $BLUE "MCP:      http://localhost:$PORT/mcp (dev mode)"
fi
if [ -z "$BACKEND_ONLY" ]; then
    print_color $BLUE "Frontend: http://localhost:$FRONTEND_PORT"
fi
print_color $BLUE "Database: $DB_NAME"
echo ""

# Function to cleanup on exit
cleanup() {
    print_color $YELLOW "\nShutting down servers..."

    if [ -n "$FRONTEND_PID" ] && kill -0 $FRONTEND_PID 2>/dev/null; then
        kill $FRONTEND_PID 2>/dev/null
        wait $FRONTEND_PID 2>/dev/null
    fi

    if [ -n "$SERVER_PID" ] && kill -0 $SERVER_PID 2>/dev/null; then
        kill $SERVER_PID 2>/dev/null
        wait $SERVER_PID 2>/dev/null
    fi

    print_color $GREEN "Shutdown complete"
}

trap cleanup EXIT INT TERM

# Activate virtual environment
source venv/bin/activate

# Start the backend server
print_color $BLUE "Starting backend..."
python src/melting/api/servers/main.py > logs/server.log 2>&1 &
SERVER_PID=$!

sleep 2

if ! kill -0 $SERVER_PID 2>/dev/null; then
    print_color $RED "Backend failed to start"
    print_color $YELLOW "Check logs/server.log for errors:"
    tail -20 logs/server.log
    exit 1
fi
print_color $GREEN "Backend started (PID: $SERVER_PID)"

# Start the frontend dev server (unless --backend-only)
if [ -z "$BACKEND_ONLY" ]; then
    if [ -d "frontend" ]; then
        print_color $BLUE "Starting frontend..."
        cd frontend

        # Install dependencies if needed
        if [ ! -d "node_modules" ]; then
            print_color $YELLOW "Installing frontend dependencies..."
            npm install
        fi

        VITE_API_PORT="${SERVER_PORT:-8000}" npm run dev > ../logs/frontend.log 2>&1 &
        FRONTEND_PID=$!
        cd ..

        sleep 3

        if kill -0 $FRONTEND_PID 2>/dev/null; then
            print_color $GREEN "Frontend started (PID: $FRONTEND_PID)"
        else
            print_color $RED "Frontend failed to start"
            print_color $YELLOW "Check logs/frontend.log for errors:"
            tail -20 logs/frontend.log
            exit 1
        fi
    else
        print_color $YELLOW "frontend/ not found - skipping frontend"
    fi
fi

echo ""
print_color $GREEN "=== Ready ==="
if [ -z "$BACKEND_ONLY" ]; then
    print_color $GREEN "Open http://localhost:$FRONTEND_PORT"
else
    print_color $GREEN "Open http://localhost:$PORT"
fi
print_color $BLUE "Logs: tail -f logs/server.log logs/frontend.log"
print_color $BLUE "Press Ctrl+C to stop"
echo ""

# Wait for backend (frontend killed on cleanup)
wait $SERVER_PID
