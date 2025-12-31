#!/bin/bash
# =============================================================================
# Run Scraper Service Locally
# =============================================================================
# Usage: ./run_local.sh [--port PORT] [--debug-logs]
#
# Prerequisites:
#   - Python 3.11+
#   - Playwright browsers installed: playwright install chromium
#   - .env file with required variables (copy from .env.example)
# =============================================================================

set -e

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
BLUE='\033[0;34m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

print_color() {
    echo -e "${1}${2}${NC}"
}

# Get script directory
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

# Default port
PORT=8001

# Parse command line arguments
while [[ $# -gt 0 ]]; do
    case $1 in
        --port)
            PORT="$2"
            shift 2
            ;;
        --debug-logs)
            DEBUG_LOGS="true"
            shift
            ;;
        --help|-h)
            echo "Usage: $0 [--port PORT] [--debug-logs]"
            echo ""
            echo "Options:"
            echo "  --port PORT     Server port (default: 8001)"
            echo "  --debug-logs    Enable debug logging"
            echo ""
            echo "Environment:"
            echo "  Copy .env.example to .env and configure before running."
            exit 0
            ;;
        *)
            echo "Unknown option: $1"
            echo "Use --help for usage information."
            exit 1
            ;;
    esac
done

print_color $BLUE "=================================================="
print_color $BLUE "  Scraper Service - Local Development"
print_color $BLUE "=================================================="

# =============================================================================
# Check .env file
# =============================================================================
if [ ! -f ".env" ]; then
    print_color $RED "❌ .env file not found!"
    print_color $YELLOW "   Copy the example and configure:"
    print_color $YELLOW "   cp .env.example .env"
    exit 1
fi

# Load environment variables
print_color $BLUE "📋 Loading environment from .env..."
set -a
source .env
set +a
print_color $GREEN "   ✅ Environment loaded"

# Override port if specified
export PORT=$PORT

# Override log level if debug requested
if [ "$DEBUG_LOGS" = "true" ]; then
    export LOG_LEVEL="DEBUG"
    print_color $YELLOW "🔍 Debug logging enabled"
fi

# =============================================================================
# Validate required environment variables
# =============================================================================
print_color $BLUE "🔐 Validating configuration..."

MISSING_VARS=""

if [ -z "$SCRAPER_AUTH_TOKEN" ]; then
    MISSING_VARS="$MISSING_VARS SCRAPER_AUTH_TOKEN"
fi

if [ -z "$OPENAI_API_KEY" ] || [ "$OPENAI_API_KEY" = "sk-your-openai-key-here" ]; then
    MISSING_VARS="$MISSING_VARS OPENAI_API_KEY"
fi

if [ -z "$WEBHOOK_SECRET" ]; then
    MISSING_VARS="$MISSING_VARS WEBHOOK_SECRET"
fi

if [ -n "$MISSING_VARS" ]; then
    print_color $RED "❌ Missing required environment variables:$MISSING_VARS"
    print_color $YELLOW "   Edit .env and set these values."
    exit 1
fi
print_color $GREEN "   ✅ Configuration valid"

# =============================================================================
# Check Python environment
# =============================================================================
print_color $BLUE "🐍 Checking Python environment..."

# Activate virtual environment if it exists
if [ -d "venv" ]; then
    source venv/bin/activate
    print_color $GREEN "   ✅ Virtual environment activated"
else
    print_color $YELLOW "   ⚠️  No venv found - using system Python"
    print_color $YELLOW "   Recommended: python -m venv venv && source venv/bin/activate && pip install -r requirements.txt"
fi

# Check dependencies
python -c "import fastapi, playwright, openai, aiosqlite" 2>/dev/null
if [ $? -ne 0 ]; then
    print_color $RED "❌ Required packages not installed"
    print_color $YELLOW "   Run: pip install -r requirements.txt"
    exit 1
fi
print_color $GREEN "   ✅ Dependencies installed"

# Check Playwright browsers
if ! playwright install --dry-run chromium 2>/dev/null | grep -q "already"; then
    print_color $YELLOW "   ⚠️  Playwright chromium may not be installed"
    print_color $YELLOW "   Run: playwright install chromium"
fi

# =============================================================================
# Kill existing process on port
# =============================================================================
if command -v lsof &> /dev/null; then
    if port_pids=$(lsof -ti:$PORT 2>/dev/null); then
        print_color $YELLOW "🔪 Killing existing process on port $PORT..."
        echo "$port_pids" | xargs kill -9 2>/dev/null || true
        sleep 1
        print_color $GREEN "   ✅ Port $PORT cleared"
    fi
fi

# =============================================================================
# Start server
# =============================================================================
print_color $GREEN ""
print_color $GREEN "🚀 Starting Scraper Service..."
print_color $BLUE "   URL: http://localhost:$PORT"
print_color $BLUE "   Health: http://localhost:$PORT/health/status"
print_color $BLUE "   Docs: http://localhost:$PORT/docs"
print_color $BLUE ""
print_color $YELLOW "   Press Ctrl+C to stop"
print_color $GREEN "=================================================="

# Run uvicorn with reload for development
exec uvicorn api.servers.main:app --host 0.0.0.0 --port $PORT --reload
