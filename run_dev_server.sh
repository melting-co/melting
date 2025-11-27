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

# Parse command line arguments
DEBUG_LOGS=""
NO_RELOAD=""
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
        *)
            echo "Unknown option: $1"
            echo "Usage: $0 [--debug-logs] [--no-reload]"
            echo "  --debug-logs   Enable debug logging"
            echo "  --no-reload    Disable auto-reload on code changes"
            exit 1
            ;;
    esac
done

print_color $BLUE "🚀 Starting Melting.io Server..."

# Activate virtual environment if it exists
if [ -d "venv" ]; then
    print_color $BLUE "   Activating virtual environment..."
    source venv/bin/activate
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

# Build the frontend
if [ -d "frontend" ]; then
    print_color $BLUE "📦 Building frontend..."
    cd frontend && npm run build
    if [ $? -ne 0 ]; then
        print_color $RED "   ❌ Frontend build failed"
        exit 1
    fi
    cd ..
    print_color $GREEN "   ✅ Frontend built successfully"
fi

# Kill any existing processes on port 8000
if command -v lsof &> /dev/null; then
    if port_pids=$(lsof -ti:8000 2>/dev/null); then
        print_color $YELLOW "   Killing existing server processes on port 8000: $port_pids"
        echo "$port_pids" | xargs kill -9 2>/dev/null
        print_color $GREEN "   ✅ Killed existing processes"
        sleep 1
    fi
fi

# Create logs directory if it doesn't exist
mkdir -p logs

# Clear old log file (no archiving)
> logs/server.log

# Set environment variables
export PYTHONPATH="${PYTHONPATH:+$PYTHONPATH:}$(pwd)/src"

# Set environment variables for better connection management
export MELTING_THREAD_POOL_SIZE=8      # Reduce from default (2*CPU+1)
export DB_POOL_MIN_SIZE=2              # Minimum connections per pool
export DB_POOL_MAX_SIZE=2              # Maximum connections per pool

print_color $BLUE "Connection limits configured:"
print_color $BLUE "  Thread pool size: 8"
print_color $BLUE "  DB pool min size: 2"
print_color $BLUE "  DB pool max size: 2"

if [ -n "$DEBUG_LOGS" ]; then
    export LOG_LEVEL="DEBUG"
    print_color $YELLOW "🔍 Debug logging enabled"
else
    export LOG_LEVEL="INFO"
fi

if [ -n "$NO_RELOAD" ]; then
    export RELOAD="false"
    print_color $YELLOW "   Auto-reload disabled"
else
    export RELOAD="true"
    print_color $YELLOW "   🔄 Hot reload enabled - code changes will reload automatically"
fi

# Start the server
print_color $BLUE "   Server will run on http://localhost:8000"
print_color $BLUE "   API docs available at http://localhost:8000/docs"
print_color $BLUE "   Press Ctrl+C to stop the server"
print_color $YELLOW "   📝 Logs: logs/server.log"

# Function to cleanup on exit
cleanup() {
    print_color $YELLOW "\n🛑 Shutting down server..."

    if [ -n "$SERVER_PID" ] && kill -0 $SERVER_PID 2>/dev/null; then
        kill $SERVER_PID 2>/dev/null
        wait $SERVER_PID 2>/dev/null
    fi

    print_color $GREEN "✅ Shutdown complete"
}

trap cleanup EXIT INT TERM

# Start the server in background with output redirected to log file
python src/melting/api/servers/main.py > logs/server.log 2>&1 &
SERVER_PID=$!

# Give the server a moment to start
sleep 2

# Check if server started successfully
if kill -0 $SERVER_PID 2>/dev/null; then
    print_color $GREEN "✅ Server started successfully (PID: $SERVER_PID)"
    print_color $GREEN "   🌐 Visit: http://localhost:8000"
    print_color $GREEN "   📚 Docs: http://localhost:8000/docs"
    print_color $YELLOW "   📝 Logs: logs/server.log"
    print_color $BLUE "\nServer running in background. Use 'tail -f logs/server.log' to view logs."
    print_color $BLUE "Press Ctrl+C to stop the server.\n"

    # Wait for the server process
    wait $SERVER_PID
else
    print_color $RED "❌ Server failed to start"
    print_color $YELLOW "Check logs/server.log for errors:"
    tail -20 logs/server.log
    exit 1
fi
