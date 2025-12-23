#!/bin/bash

# Melting Test Runner

# Exit on error
set -e

# Get script directory and project root
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"

# Set PYTHONPATH to include src directory and scraper microservice
export PYTHONPATH="$PROJECT_ROOT/src:$PROJECT_ROOT/services/scraper:$PYTHONPATH"

# Colors
RED='\033[0;31m'
GREEN='\033[0;32m'
BLUE='\033[0;34m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

# Print functions
print_info() {
    echo -e "${BLUE}$1${NC}"
}

print_success() {
    echo -e "${GREEN}✓ $1${NC}"
}

print_error() {
    echo -e "${RED}✗ $1${NC}"
}

print_warning() {
    echo -e "${YELLOW}⚠ $1${NC}"
}

# Show usage
show_usage() {
    echo "Usage: $0 [OPTIONS]"
    echo ""
    echo "Options:"
    echo "  --module             Run only module tests (fast, no server needed)"
    echo "  --e2e                Run only E2E tests (requires running server)"
    echo "  --services           Run only microservice tests (scraper service)"
    echo "  --test TEST_NAME     Run specific test (e.g., test_auth_manager:test_login)"
    echo "  --coverage           Generate coverage report"
    echo "  --verbose            Show detailed output"
    echo "  --info-logs          Show INFO level logs (API calls, DB queries)"
    echo "  --test-output        Show test print output (disable capture)"
    echo "  --rerecord           Re-record VCR cassettes (for E2E tests)"
    echo "  --help               Show this help message"
    echo ""
    echo "Debugging:"
    echo "  For debugging failures, ALWAYS use both flags:"
    echo "  $0 --test test_name:function --info-logs --test-output"
    echo ""
    echo "Examples:"
    echo "  $0                                    Run all tests"
    echo "  $0 --module                           Run module tests only"
    echo "  $0 --e2e                              Run E2E tests only"
    echo "  $0 --test test_auth_manager           Run specific test file"
    echo "  $0 --test test_auth_manager:test_login  Run specific test"
    echo "  $0 --info-logs --test-output          Run with full debug output"
    echo "  $0 --coverage                         Run with coverage report"
    echo ""
}

# Default values
TEST_TYPE="all"
COVERAGE=false
VERBOSE=false
RERECORD=false
SPECIFIC_TEST=""
E2E_SERVER_REQUIRED=false
TEST_SERVER_PORT=8001
TEST_SERVER_PID=""
START_TEST_SERVER=false
INFO_LOGS=false
TEST_OUTPUT=false

# Parse arguments
while [[ $# -gt 0 ]]; do
    case $1 in
        --module)
            TEST_TYPE="module"
            shift
            ;;
        --e2e)
            TEST_TYPE="e2e"
            E2E_SERVER_REQUIRED=true
            shift
            ;;
        --services)
            TEST_TYPE="services"
            shift
            ;;
        --test)
            SPECIFIC_TEST="$2"
            shift 2
            ;;
        --coverage)
            COVERAGE=true
            shift
            ;;
        --verbose|-v)
            VERBOSE=true
            shift
            ;;
        --info-logs)
            INFO_LOGS=true
            shift
            ;;
        --test-output)
            TEST_OUTPUT=true
            shift
            ;;
        --rerecord)
            RERECORD=true
            shift
            ;;
        --help|-h)
            show_usage
            exit 0
            ;;
        *)
            print_error "Unknown option: $1"
            show_usage
            exit 1
            ;;
    esac
done

print_info "🧪 Melting Test Runner\n"

# Load environment variables from .env
if [ -f "$PROJECT_ROOT/.env" ]; then
    set -a  # Automatically export all variables
    source "$PROJECT_ROOT/.env"
    set +a
fi

# Set test environment variables
# Using separate test database to prevent tests from affecting dev data
export DATABASE_URL="postgresql://${DB_USER}:${DB_PASSWORD}@${DB_HOST}:${DB_PORT}/melting_test"
export ENVIRONMENT="test"

# Disable rate limiting for tests (prevents 429 errors during rapid login attempts)
export DISABLE_RATE_LIMIT="true"

# Set log level based on --info-logs flag
if [ "$INFO_LOGS" = true ]; then
    export LOG_LEVEL="INFO"
    print_info "INFO level logging enabled"
else
    export LOG_LEVEL="ERROR"  # Quiet logs during tests
fi

# Set VCR record mode
if [ "$RERECORD" = true ]; then
    export VCR_RECORD_MODE="all"  # Re-record all cassettes
    print_warning "VCR re-record mode enabled - will overwrite existing cassettes"
else
    export VCR_RECORD_MODE="once"  # Default: record once, replay forever
fi

# Export password for psql
export PGPASSWORD="${DB_PASSWORD}"

# Check if test database exists, create if not
print_info "Checking test database..."
if ! psql -h "${DB_HOST}" -p "${DB_PORT}" -U "${DB_USER}" -d melting_test -c "SELECT 1" > /dev/null 2>&1; then
    print_warning "Test database not found, creating it..."
    if ! "$PROJECT_ROOT/scripts/setup_test_database.sh"; then
        print_error "Failed to create test database!"
        exit 1
    fi
fi
print_success "Test database ready"

# Function to start test server
start_test_server() {
    print_info "Starting test server on port $TEST_SERVER_PORT..."

    # Start test server in background, redirect output to log file
    mkdir -p "$PROJECT_ROOT/logs"
    "$PROJECT_ROOT/scripts/run_test_server.sh" --port "$TEST_SERVER_PORT" > "$PROJECT_ROOT/logs/test_server.log" 2>&1 &
    TEST_SERVER_PID=$!

    # Wait for server to be ready
    print_info "Waiting for test server to be ready..."
    MAX_WAIT=30
    WAITED=0
    while [ $WAITED -lt $MAX_WAIT ]; do
        if curl -s "http://localhost:$TEST_SERVER_PORT/health" > /dev/null 2>&1; then
            print_success "Test server is running (PID: $TEST_SERVER_PID)"
            START_TEST_SERVER=true
            return 0
        fi
        sleep 1
        WAITED=$((WAITED + 1))
    done

    print_error "Test server failed to start after ${MAX_WAIT}s"
    print_warning "Check logs/test_server.log for errors"
    kill -9 $TEST_SERVER_PID 2>/dev/null || true
    return 1
}

# Function to stop test server
stop_test_server() {
    if [ -n "$TEST_SERVER_PID" ] && [ "$START_TEST_SERVER" = true ]; then
        print_info "Stopping test server (PID: $TEST_SERVER_PID)..."
        kill $TEST_SERVER_PID 2>/dev/null || true
        wait $TEST_SERVER_PID 2>/dev/null || true
        print_success "Test server stopped"
    fi
}

# Trap to ensure test server is stopped on exit
trap stop_test_server EXIT INT TERM

# Check if server is running for E2E tests
if [ "$TEST_TYPE" = "e2e" ] || [ "$TEST_TYPE" = "all" ]; then
    print_info "E2E tests enabled - checking for test server..."

    # Check if a server is already running on test port
    if curl -s "http://localhost:$TEST_SERVER_PORT/health" > /dev/null 2>&1; then
        print_warning "Server already running on port $TEST_SERVER_PORT"
        print_warning "Using existing server for tests"
    else
        # Start our own test server
        if ! start_test_server; then
            if [ "$TEST_TYPE" = "e2e" ]; then
                print_error "Cannot run E2E tests without a server"
                exit 1
            else
                print_warning "Skipping E2E tests - server not available"
                TEST_TYPE="module"
            fi
        fi
    fi

    # Update base URL for E2E tests
    export TEST_BASE_URL="http://localhost:$TEST_SERVER_PORT"
fi

# Build pytest command
PYTEST_CMD="pytest"
PYTEST_ARGS=""

# Add verbosity for tracebacks, but keep dots format
# (Don't use -v flag which shows one test per line)
if [ "$VERBOSE" = true ]; then
    PYTEST_ARGS="$PYTEST_ARGS --tb=long"
fi

# Add test output flag (disable capture)
if [ "$TEST_OUTPUT" = true ]; then
    PYTEST_ARGS="$PYTEST_ARGS -s"
    print_info "Test output mode enabled (capture disabled)"
fi

# Add coverage
if [ "$COVERAGE" = true ]; then
    PYTEST_ARGS="$PYTEST_ARGS --cov=melting --cov-report=term-missing --cov-report=html"
fi

# Determine what to test
if [ -n "$SPECIFIC_TEST" ]; then
    # Specific test - respect TEST_TYPE if set
    print_info "Running specific test: $SPECIFIC_TEST\n"

    # Determine test directory based on TEST_TYPE
    if [ "$TEST_TYPE" = "module" ]; then
        TEST_DIR="tests/module"
    elif [ "$TEST_TYPE" = "e2e" ]; then
        TEST_DIR="tests/e2e"
    elif [ "$TEST_TYPE" = "services" ]; then
        TEST_DIR="tests/services/scraper"
    else
        # If no type specified, try both
        if [[ "$SPECIFIC_TEST" == *":"* ]]; then
            # With function name, can't try both - default to module
            TEST_DIR="tests/module"
        else
            # Without function, try both
            PYTEST_ARGS="$PYTEST_ARGS tests/module/$SPECIFIC_TEST.py tests/e2e/$SPECIFIC_TEST.py"
            TEST_DIR=""
        fi
    fi

    # Add test path if TEST_DIR was determined
    if [ -n "$TEST_DIR" ]; then
        if [[ "$SPECIFIC_TEST" == *":"* ]]; then
            # Full test path with function (e.g., test_auth_manager:test_login)
            # Split on colon: file_part:function_part -> file_part.py::function_part
            TEST_FILE="${SPECIFIC_TEST%%:*}"
            TEST_FUNCTION="${SPECIFIC_TEST#*:}"
            PYTEST_ARGS="$PYTEST_ARGS $TEST_DIR/$TEST_FILE.py::$TEST_FUNCTION"
        else
            # Just file name
            PYTEST_ARGS="$PYTEST_ARGS $TEST_DIR/$SPECIFIC_TEST.py"
        fi
    fi
elif [ "$TEST_TYPE" = "module" ]; then
    print_info "Running module tests...\n"
    PYTEST_ARGS="$PYTEST_ARGS tests/module/"
elif [ "$TEST_TYPE" = "e2e" ]; then
    print_info "Running E2E tests...\n"
    PYTEST_ARGS="$PYTEST_ARGS tests/e2e/"
elif [ "$TEST_TYPE" = "services" ]; then
    print_info "Running microservice tests...\n"
    PYTEST_ARGS="$PYTEST_ARGS tests/services/"
else
    print_info "Running all tests...\n"
    PYTEST_ARGS="$PYTEST_ARGS tests/"
fi

# Run tests
$PYTEST_CMD $PYTEST_ARGS

# Check exit code
if [ $? -eq 0 ]; then
    echo ""
    print_success "All tests passed!"

    # Show coverage location if generated
    if [ "$COVERAGE" = true ]; then
        print_info "Coverage report: htmlcov/index.html"
    fi

    exit 0
else
    echo ""
    print_error "Tests failed!"
    exit 1
fi
