#!/bin/bash
# Run Tests

cd "$(dirname "${BASH_SOURCE[0]}")/.."
mkdir -p logs
./tests/run_tests.sh "$@"
