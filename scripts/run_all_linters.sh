#!/bin/bash
# Master script to run all linters and security scanners
#
# Usage:
#   ./scripts/run_all_linters.sh           # Run all checks
#   ./scripts/run_all_linters.sh --quick   # Run only fast checks (skip security scanners)
#   ./scripts/run_all_linters.sh --fix     # Run ruff with --fix to auto-fix issues
#
# Exit codes:
#   0 - All checks passed
#   N - Number of checks that failed

set -o pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(dirname "$SCRIPT_DIR")"

cd "$PROJECT_ROOT" || exit 1

FAILED=0
PASSED=0
SKIPPED=0

QUICK_MODE=false
FIX_MODE=false

# Parse arguments
for arg in "$@"; do
    case $arg in
        --quick)
            QUICK_MODE=true
            ;;
        --fix)
            FIX_MODE=true
            ;;
    esac
done

run_check() {
    local name=$1
    local cmd=$2
    local skip_in_quick=${3:-false}

    if [ "$QUICK_MODE" = true ] && [ "$skip_in_quick" = true ]; then
        echo "- $name skipped (quick mode)"
        ((SKIPPED++))
        echo ""
        return
    fi

    echo "--- Running: $name ---"

    if eval "$cmd"; then
        echo "[PASS] $name passed"
        ((PASSED++))
    else
        local code=$?
        if [ $code -eq 127 ]; then
            echo "[SKIP] $name skipped (not installed)"
            ((SKIPPED++))
        else
            echo "[FAIL] $name failed"
            ((FAILED++))
        fi
    fi
    echo ""
}

# -------------------------------------------------
# Tool runners with fallback logic
# -------------------------------------------------

run_semgrep() {
    if command -v semgrep &> /dev/null; then
        semgrep --config .semgrep.yml src/melting/
    elif command -v docker &> /dev/null; then
        echo "(using Docker)"
        docker run --rm -v "$(pwd):/src" returntocorp/semgrep \
            semgrep --config /src/.semgrep.yml /src/src/melting/
    else
        echo "SKIP: semgrep not installed (use Docker or isolated venv)"
        return 0
    fi
}

run_trivy() {
    if [ ! -f "Dockerfile" ]; then
        echo "SKIP: No Dockerfile found"
        return 0
    fi
    if ! command -v trivy &> /dev/null; then
        echo "SKIP: trivy not installed"
        return 0
    fi
    trivy fs --security-checks vuln,config .
}

echo "========================================"
echo "        Melting Linting & Security"
echo "========================================"
echo ""

# -------------------------------------------------
# Phase 1: Core Linting
# -------------------------------------------------
echo "> Phase 1: Core Linting"
echo ""

if [ "$FIX_MODE" = true ]; then
    run_check "Ruff (with --fix)" "ruff check src/melting/ --fix"
else
    run_check "Ruff" "ruff check src/melting/"
fi

run_check "Mypy" "mypy src/melting/"

# -------------------------------------------------
# Phase 2: Security Scanners
# -------------------------------------------------
echo "> Phase 2: Security Scanners"
echo ""

run_check "Bandit" "bandit -r src/melting/ -c pyproject.toml -f txt"
run_check "Semgrep" "run_semgrep" true
run_check "pip-audit" "pip-audit --skip-editable" true
run_check "Trivy" "run_trivy" true

# -------------------------------------------------
# Phase 3: Custom Checkers
# -------------------------------------------------
echo "> Phase 3: Custom Architecture Checkers"
echo ""

run_check "DAO Usage" "python scripts/lint_dao_usage.py"
run_check "SQL Injection" "python scripts/lint_sql_injection.py"
run_check "SQL Only in DAO" "python scripts/lint_sql_only_in_dao.py"
run_check "Module Boundaries" "python scripts/lint_module_boundaries.py"
run_check "Async Hygiene" "python scripts/lint_async_hygiene.py"
run_check "Route Decorators" "python scripts/lint_route_decorators.py"
run_check "Endpoint Coverage" "python scripts/lint_endpoint_coverage.py"
run_check "CLAUDE.md Principles" "python scripts/lint_claude_principles.py"

# -------------------------------------------------
# Summary
# -------------------------------------------------
echo "========================================="
echo ""

if [ $FAILED -eq 0 ]; then
    echo "All checks passed!"
else
    echo "Some checks failed"
fi

echo ""
echo "Results: $PASSED passed, $FAILED failed, $SKIPPED skipped"
echo ""

exit $FAILED
