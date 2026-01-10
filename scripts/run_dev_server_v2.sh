#!/bin/bash

# Run V2 Development Server
# Starts the Melting V2 FastAPI server with logging to logs/server.log
# Usage: ./scripts/run_dev_server_v2.sh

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

# Get project root directory
PROJECT_ROOT="$( cd "$( dirname "${BASH_SOURCE[0]}" )/.." && pwd )"
cd "$PROJECT_ROOT"

print_color $BLUE "=== Starting Melting V2 Development Server ==="

# Load environment variables
if [ -f .env ]; then
    set -a
    source .env
    set +a
fi

# Check that we're using V2 database
if [ "$DB_NAME" != "melting_v2_db" ]; then
    print_color $YELLOW "WARNING: DB_NAME is set to '$DB_NAME', not 'melting_v2_db'"
    print_color $YELLOW "For V2 development, update your .env file:"
    print_color $YELLOW "  DB_NAME=melting_v2_db"
    echo ""
    read -p "Continue anyway? (y/N) " -n 1 -r
    echo
    if [[ ! $REPLY =~ ^[Yy]$ ]]; then
        exit 1
    fi
fi

# Kill any existing processes on port 8000
if command -v lsof &> /dev/null; then
    if port_pids=$(lsof -ti:8000 2>/dev/null); then
        print_color $YELLOW "Killing existing server processes on port 8000: $port_pids"
        echo "$port_pids" | xargs kill -9 2>/dev/null
        print_color $GREEN "Killed existing processes"
        sleep 1
    fi
fi

# Create logs directory if it doesn't exist
mkdir -p logs

# Clear old log file
> logs/server.log

# Set environment variables
export PYTHONPATH="${PYTHONPATH:+$PYTHONPATH:}$(pwd)/src"

# Server configuration
HOST="${SERVER_HOST:-0.0.0.0}"
PORT="${SERVER_PORT:-8000}"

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
    print_color $YELLOW "Hot reload enabled - code changes will reload automatically"
fi

print_color $BLUE "Host: $HOST"
print_color $BLUE "Port: $PORT"
print_color $BLUE "Database: $DB_NAME"
print_color $BLUE "Log file: logs/server.log"
echo ""
print_color $BLUE "API docs: http://localhost:$PORT/docs"
print_color $BLUE "Health:   http://localhost:$PORT/health"
echo ""

# Function to cleanup on exit
cleanup() {
    print_color $YELLOW "\nShutting down server..."

    if [ -n "$SERVER_PID" ] && kill -0 $SERVER_PID 2>/dev/null; then
        kill $SERVER_PID 2>/dev/null
        wait $SERVER_PID 2>/dev/null
    fi

    print_color $GREEN "Shutdown complete"
}

trap cleanup EXIT INT TERM

# Activate virtual environment
source venv/bin/activate

# Start the server in background with output redirected to log file
python src/melting_v2/api/servers/main.py > logs/server.log 2>&1 &
SERVER_PID=$!

# Give the server a moment to start
sleep 2

# Check if server started successfully
if kill -0 $SERVER_PID 2>/dev/null; then
    print_color $GREEN "Server started successfully (PID: $SERVER_PID)"
    print_color $GREEN "Visit: http://localhost:$PORT"
    print_color $GREEN "Docs: http://localhost:$PORT/docs"
    print_color $YELLOW "Logs: logs/server.log"
    print_color $BLUE "\nServer running in background. Use 'tail -f logs/server.log' to view logs."
    print_color $BLUE "Press Ctrl+C to stop the server.\n"

    # Wait for the server process
    wait $SERVER_PID
else
    print_color $RED "Server failed to start"
    print_color $YELLOW "Check logs/server.log for errors:"
    tail -20 logs/server.log
    exit 1
fi
