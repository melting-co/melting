#!/bin/bash

# Melting.io Test Runner
# Simplified version of DataLinx test runner (no LLM playback)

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
    echo "  --module             Run only module tests (fast, no server needed)"
    echo "  --e2e                Run only E2E tests (requires running server)"
    echo "  --test TEST_NAME     Run specific test (e.g., test_auth_manager:test_login)"
    echo "  --coverage           Generate coverage report"
    echo "  --verbose            Show detailed output"
    echo "  --help               Show this help message"
    echo ""
    echo "Examples:"
    echo "  $0                                    Run all tests"
    echo "  $0 --module                           Run module tests only"
    echo "  $0 --e2e                              Run E2E tests only"
    echo "  $0 --test test_auth_manager           Run specific test file"
    echo "  $0 --test test_auth_manager:test_login  Run specific test"
    echo "  $0 --coverage                         Run with coverage report"
    echo ""
}

# Default values
TEST_TYPE="all"
COVERAGE=false
VERBOSE=false
SPECIFIC_TEST=""
E2E_SERVER_REQUIRED=false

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

print_info "🧪 Melting.io Test Runner\n"

# Load environment variables from .env
if [ -f "$PROJECT_ROOT/.env" ]; then
    export $(grep -v '^#' "$PROJECT_ROOT/.env" | xargs)
fi

# Set test environment variables
export DATABASE_URL="postgresql://${DB_USER}:${DB_PASSWORD}@${DB_HOST}:${DB_PORT}/melting_test"
export ENVIRONMENT="test"
export LOG_LEVEL="ERROR"  # Quiet logs during tests

# Export password for psql
export PGPASSWORD="${DB_PASSWORD}"

# Check if test database exists
print_info "Checking test database..."
if ! psql -h "${DB_HOST}" -p "${DB_PORT}" -U "${DB_USER}" -d melting_test -c "SELECT 1" > /dev/null 2>&1; then
    print_error "Test database not found!"
    print_warning "Please run the setup script first:"
    print_warning "  ./scripts/setup_test_database.sh"
    exit 1
fi
print_success "Test database ready"

# Check if server is running for E2E tests
if [ "$E2E_SERVER_REQUIRED" = true ] || [ "$TEST_TYPE" = "all" ] || [ "$TEST_TYPE" = "e2e" ]; then
    if ! curl -s http://localhost:8000/health > /dev/null 2>&1; then
        print_warning "Server not running at http://localhost:8000"
        print_warning "E2E tests require a running server. Start with:"
        print_warning "  python src/melting/api/servers/main.py"
        if [ "$TEST_TYPE" = "e2e" ]; then
            exit 1
        else
            print_warning "Skipping E2E tests..."
            TEST_TYPE="module"
        fi
    else
        print_success "Server is running"
    fi
fi

# Build pytest command
PYTEST_CMD="pytest"
PYTEST_ARGS=""

# Add verbosity
if [ "$VERBOSE" = true ]; then
    PYTEST_ARGS="$PYTEST_ARGS -vv"
else
    PYTEST_ARGS="$PYTEST_ARGS -v"
fi

# Add coverage
if [ "$COVERAGE" = true ]; then
    PYTEST_ARGS="$PYTEST_ARGS --cov=melting --cov-report=term-missing --cov-report=html"
fi

# Determine what to test
if [ -n "$SPECIFIC_TEST" ]; then
    # Specific test
    print_info "Running specific test: $SPECIFIC_TEST\n"
    if [[ "$SPECIFIC_TEST" == *":"* ]]; then
        # Full test path with function (e.g., test_auth_manager:test_login)
        PYTEST_ARGS="$PYTEST_ARGS tests/module/$SPECIFIC_TEST.py"
    else
        # Just file name
        PYTEST_ARGS="$PYTEST_ARGS tests/module/$SPECIFIC_TEST.py tests/e2e/$SPECIFIC_TEST.py"
    fi
elif [ "$TEST_TYPE" = "module" ]; then
    print_info "Running module tests...\n"
    PYTEST_ARGS="$PYTEST_ARGS tests/module/"
elif [ "$TEST_TYPE" = "e2e" ]; then
    print_info "Running E2E tests...\n"
    PYTEST_ARGS="$PYTEST_ARGS tests/e2e/"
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
