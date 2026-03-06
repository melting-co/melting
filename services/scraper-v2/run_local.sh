#!/bin/bash
# Run Scraper Service v2 Locally
# URL: http://localhost:8001

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "$SCRIPT_DIR/../.." && pwd)"

# Source main .env (has OPENAI_API_KEY, etc.)
if [ -f "$PROJECT_ROOT/.env" ]; then
    set -a
    source "$PROJECT_ROOT/.env"
    set +a
fi

# Source scraper .env (for scraper-specific vars)
if [ -f "$SCRIPT_DIR/.env" ]; then
    set -a
    source "$SCRIPT_DIR/.env"
    set +a
fi

cd "$SCRIPT_DIR"

# Activate venv (try both uv and standard venv)
if [ -d ".venv" ]; then
    source .venv/bin/activate
elif [ -d "venv" ]; then
    source venv/bin/activate
else
    echo "No venv found. Run: uv venv && uv sync"
    exit 1
fi

export PORT=${PORT:-8001}

echo "Starting Scraper Service v2 on http://localhost:$PORT"
exec uvicorn src.app:app --host 0.0.0.0 --port $PORT --reload
