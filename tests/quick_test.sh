#!/bin/bash
# Quick test runner - runs module tests only (no setup)
# Use this during development for fast feedback

# Get project root
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"

export PYTHONPATH="$PROJECT_ROOT/src:$PYTHONPATH"
export DATABASE_URL="postgresql://melting:melting@localhost:5432/melting_test"
export ENVIRONMENT="test"

pytest tests/module/ -v "$@"
