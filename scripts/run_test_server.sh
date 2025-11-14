#!/bin/bash

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
BLUE='\033[0;34m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

print_color() {
    echo -e "${1}${2}${NC}"
}

# Default port (use 8001 to avoid conflict with dev server on 8000)
PORT=8001

# Parse command line arguments
while [[ $# -gt 0 ]]; do
    case $1 in
        --port)
            PORT="$2"
            shift 2
            ;;
        --debug-logs)
            DEBUG_LOGS="--log-level DEBUG"
            shift
            ;;
        *)
            echo "Unknown option: $1"
            echo "Usage: $0 [--port PORT] [--debug-logs]"
            echo "  --port            API port (default: 8001)"
            echo "  --debug-logs      Enable debug logging"
            exit 1
            ;;
    esac
done

print_color $BLUE "🧪 Starting Melting.io Test Server..."
print_color $BLUE "   API port: $PORT"

# Get script directory and project root
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"

# Activate virtual environment if it exists
if [ -d "$PROJECT_ROOT/venv" ]; then
    print_color $BLUE "   Activating virtual environment..."
    source "$PROJECT_ROOT/venv/bin/activate"
    print_color $GREEN "   ✅ Virtual environment activated"
else
    print_color $YELLOW "   ⚠️  No virtual environment found - using system Python"
fi

# Check if required packages are installed
print_color $BLUE "   Checking dependencies..."
python -c "import fastapi, asyncpg, dotenv" 2>/dev/null
if [ $? -ne 0 ]; then
    print_color $RED "   ❌ Required packages not installed"
    print_color $YELLOW "   Run: pip install -r requirements.txt"
    exit 1
fi
print_color $GREEN "   ✅ Dependencies installed"

# Kill any existing processes on the specified port
if command -v lsof &> /dev/null; then
    if port_pids=$(lsof -ti:$PORT 2>/dev/null); then
        print_color $YELLOW "   Killing existing processes on port $PORT: $port_pids"
        echo "$port_pids" | xargs kill -9 2>/dev/null
        print_color $GREEN "   ✅ Killed processes on port $PORT"
        sleep 1
    fi
fi

# Load environment variables from .env
if [ -f "$PROJECT_ROOT/.env" ]; then
    print_color $BLUE "   Loading environment from .env..."
    export $(grep -v '^#' "$PROJECT_ROOT/.env" | xargs)
    print_color $GREEN "   ✅ Environment loaded"
fi

# Server configuration
print_color $GREEN "🔐 Using test database configuration"
if [ -n "$DEBUG_LOGS" ]; then
    print_color $YELLOW "🔍 Debug logging enabled"
    export LOG_LEVEL="DEBUG"
else
    export LOG_LEVEL="INFO"
fi

# Set test environment variables
# Using same database as dev (DataLinx pattern: data isolation via user/company IDs)
export ENVIRONMENT="test"
export DATABASE_URL="postgresql://${DB_USER}:${DB_PASSWORD}@${DB_HOST}:${DB_PORT}/melting_db"
export DB_NAME="melting_db"  # Same database as dev, isolated via test user
export SERVER_PORT="$PORT"
export RELOAD="false"  # Disable hot reload for tests

# Set connection limits for test server
export MELTING_THREAD_POOL_SIZE=4
export DB_POOL_MIN_SIZE=2
export DB_POOL_MAX_SIZE=2

print_color $BLUE "   Test server will run on http://localhost:$PORT"
print_color $BLUE "   Using database: melting_db (shared with dev, isolated via test user)"
print_color $BLUE "   Press Ctrl+C to stop the server"

# Create logs directory if it doesn't exist
mkdir -p "$PROJECT_ROOT/logs"

# Clear old test server log file
> "$PROJECT_ROOT/logs/test_server.log"

# Function to cleanup on exit
cleanup() {
    print_color $YELLOW "\n🛑 Shutting down test server..."

    if [ -n "$SERVER_PID" ] && kill -0 $SERVER_PID 2>/dev/null; then
        kill $SERVER_PID 2>/dev/null
        wait $SERVER_PID 2>/dev/null
    fi

    print_color $GREEN "✅ Shutdown complete"
}

trap cleanup EXIT INT TERM

# Ensure PYTHONPATH includes src directory
export PYTHONPATH="${PYTHONPATH:+$PYTHONPATH:}$PROJECT_ROOT/src"

print_color $YELLOW "   📝 Logs: logs/test_server.log"

# Start the main server (redirect output to test_server.log)
python "$PROJECT_ROOT/src/melting/api/servers/main.py" > "$PROJECT_ROOT/logs/test_server.log" 2>&1 &
SERVER_PID=$!

# Give the server a moment to start
sleep 3

# Check if server started successfully
if kill -0 $SERVER_PID 2>/dev/null; then
    print_color $GREEN "✅ Test server started successfully (PID: $SERVER_PID)"
    print_color $BLUE "   API endpoint: http://localhost:$PORT"
    print_color $BLUE "   Health check: http://localhost:$PORT/health"

    # Wait for the server process
    wait $SERVER_PID
else
    print_color $RED "❌ Server failed to start"
    exit 1
fi
