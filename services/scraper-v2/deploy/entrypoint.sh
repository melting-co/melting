#!/bin/bash
# Start Xvfb (virtual display) for headed Chrome in Docker
Xvfb :99 -screen 0 1536x864x24 -nolisten tcp &
export DISPLAY=:99

# Wait for Xvfb to be ready
sleep 1

# Start the application
exec uvicorn src.app:app --host 0.0.0.0 --port "${PORT:-8080}"
