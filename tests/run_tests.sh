#!/bin/bash

# Melting V2 Test Runner
# Runs tests for the V2 backend rewrite

# Exit on error
set -e

# Get script directory and project root
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"

# Set PYTHONPATH to include src directory
export PYTHONPATH="$PROJECT_ROOT/src:$PYTHONPATH"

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
    echo "  --fast               Run only unit tests (no DB, fastest)"
    echo "  --no-smoke           Exclude smoke tests (skip external API tests)"
    echo "  --integration        Run only integration tests (fast, no server needed)"
    echo "  --test TEST_NAME     Run specific test file or test (e.g., test_companies_dao or test_companies_dao:test_create)"
    echo "  --coverage           Generate coverage report"
    echo "  --verbose            Show detailed output"
    echo "  --info-logs          Show INFO level logs"
    echo "  --test-output        Show test print output (disable capture)"
    echo "  --help               Show this help message"
    echo ""
    echo "Examples:"
    echo "  $0                                    Run all V2 tests"
    echo "  $0 --fast                             Run unit tests only (fastest)"
    echo "  $0 --no-smoke                         Run all tests except smoke tests"
    echo "  $0 --integration                      Run integration tests only"
    echo "  $0 --test test_companies_dao          Run specific test file"
    echo "  $0 --test test_companies_dao:test_create  Run specific test"
    echo "  $0 --info-logs --test-output          Run with full debug output"
    echo ""
}

# Default values
TEST_TYPE="all"
COVERAGE=false
VERBOSE=false
SPECIFIC_TEST=""
INFO_LOGS=false
TEST_OUTPUT=false
FAST_MODE=false
NO_SMOKE=false

# Parse arguments
while [[ $# -gt 0 ]]; do
    case $1 in
        --fast)
            FAST_MODE=true
            shift
            ;;
        --no-smoke)
            NO_SMOKE=true
            shift
            ;;
        --integration)
            TEST_TYPE="integration"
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

print_info "🧪 Melting V2 Test Runner\n"

# Load environment variables from .env
if [ -f "$PROJECT_ROOT/.env" ]; then
    set -a  # Automatically export all variables
    source "$PROJECT_ROOT/.env"
    set +a
fi

# Set test environment variables
# V2 uses separate test database: melting_test_v2
export DATABASE_URL="postgresql://${DB_USER}:${DB_PASSWORD}@${DB_HOST}:${DB_PORT}/melting_test_v2"
export DB_NAME="melting_test_v2"
export ENVIRONMENT="test"

# Disable rate limiting for tests
export DISABLE_RATE_LIMIT="true"

# Set log level based on --info-logs flag
if [ "$INFO_LOGS" = true ]; then
    export LOG_LEVEL="INFO"
    print_info "INFO level logging enabled"
else
    export LOG_LEVEL="ERROR"  # Quiet logs during tests
fi

# Export password for psql
export PGPASSWORD="${DB_PASSWORD}"

# Check if V2 test database exists, create if not
print_info "Checking V2 test database..."
if ! psql -h "${DB_HOST}" -p "${DB_PORT}" -U "${DB_USER}" -d melting_test_v2 -c "SELECT 1" > /dev/null 2>&1; then
    print_warning "V2 test database not found, creating it..."
    if ! "$PROJECT_ROOT/scripts/setup_test_database.sh"; then
        print_error "Failed to create V2 test database!"
        exit 1
    fi
fi
print_success "V2 test database ready"

# Build pytest command
PYTEST_CMD="python -m pytest"
PYTEST_ARGS=""

# Add verbosity for tracebacks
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

# Apply marker filters
if [ "$FAST_MODE" = true ]; then
    PYTEST_ARGS="$PYTEST_ARGS -m unit"
    print_info "Fast mode: running unit tests only"
elif [ "$NO_SMOKE" = true ]; then
    PYTEST_ARGS="$PYTEST_ARGS -m 'not smoke'"
    print_info "Excluding smoke tests"
fi

# Determine what to test
if [ -n "$SPECIFIC_TEST" ]; then
    # Specific test
    print_info "Running specific test: $SPECIFIC_TEST\n"

    # All integration tests are in tests/integration/ (flat structure)
    TEST_DIR="tests/integration"

    if [[ "$SPECIFIC_TEST" == *":"* ]]; then
        # File with test function - use -k for keyword matching (works with test classes)
        TEST_FILE="${SPECIFIC_TEST%%:*}"
        TEST_FUNCTION="${SPECIFIC_TEST#*:}"
        PYTEST_ARGS="$PYTEST_ARGS $TEST_DIR/$TEST_FILE.py -k $TEST_FUNCTION"
    else
        # Just file name
        PYTEST_ARGS="$PYTEST_ARGS $TEST_DIR/$SPECIFIC_TEST.py"
    fi
elif [ "$TEST_TYPE" = "integration" ]; then
    print_info "Running V2 integration tests...\n"
    PYTEST_ARGS="$PYTEST_ARGS tests/integration/"
else
    print_info "Running all V2 tests...\n"
    PYTEST_ARGS="$PYTEST_ARGS tests/"
fi

# Run tests
$PYTEST_CMD $PYTEST_ARGS

# Check exit code
if [ $? -eq 0 ]; then
    echo ""
    print_success "All V2 tests passed!"

    # Show coverage location if generated
    if [ "$COVERAGE" = true ]; then
        print_info "Coverage report: htmlcov/index.html"
    fi

    exit 0
else
    echo ""
    print_error "V2 tests failed!"
    exit 1
fi
