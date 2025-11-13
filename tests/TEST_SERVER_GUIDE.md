# Test Server Guide

## Overview

Melting.io uses **separate servers** for development and testing to prevent conflicts and ensure test isolation.

### Server Configuration

| Purpose | Port | Database | Command |
|---------|------|----------|---------|
| **Development** | 8000 | `melting` | `./run_dev_server.sh` |
| **Testing** | 8001 | `melting_test` | `./scripts/run_test_server.sh` |

## Why Separate Test Server?

1. **Port Isolation**: Dev server (8000) and test server (8001) don't conflict
2. **Database Isolation**: Tests use `melting_test` database, not production
3. **Configuration Isolation**: Test server has different settings (no hot reload, test env vars)
4. **Parallel Development**: Run tests while dev server is running

## Automatic Test Server Management

The test runner (`./tests/run_tests.sh`) **automatically manages the test server**:

```bash
# Runs E2E tests - automatically starts/stops test server
./tests/run_tests.sh --e2e

# Runs all tests (module + E2E) - automatically starts/stops test server
./tests/run_tests.sh
```

The test runner will:
1. Check if a server is already running on port 8001
2. If not, start the test server automatically
3. Wait for server to be ready (health check)
4. Run the tests
5. Stop the test server when done

## Manual Test Server Usage

### Start Test Server

```bash
# Start on default port 8001
./scripts/run_test_server.sh

# Start on custom port
./scripts/run_test_server.sh --port 8002

# Start with debug logs
./scripts/run_test_server.sh --debug-logs
```

### Stop Test Server

```bash
# Press Ctrl+C in the terminal where it's running

# Or kill the process
lsof -ti:8001 | xargs kill
```

## Test Server Features

### Environment Variables

The test server automatically sets:

```bash
ENVIRONMENT=test                    # Test mode
DATABASE_URL=postgresql://...melting_test  # Test database
SERVER_PORT=8001                    # Test port
LOG_LEVEL=INFO                      # Log level (or DEBUG with --debug-logs)
RELOAD=false                        # No hot reload during tests
MELTING_THREAD_POOL_SIZE=4         # Reduced for tests
DB_POOL_MIN_SIZE=2                 # Test pool limits
DB_POOL_MAX_SIZE=2
```

### Logs

Test server logs are written to:
- **Location**: `logs/test_server.log`
- **When to check**: If test server fails to start or tests fail unexpectedly

```bash
# View test server logs
tail -f logs/test_server.log

# View last 50 lines
tail -50 logs/test_server.log
```

## Running Tests

### Module Tests (No Server Needed)

```bash
# Fast unit tests - no server required
./tests/run_tests.sh --module
```

### E2E Tests (Server Required)

```bash
# Automatically starts/stops test server
./tests/run_tests.sh --e2e

# Or manually start server first
./scripts/run_test_server.sh &
./tests/run_tests.sh --e2e
```

### All Tests

```bash
# Runs module tests + E2E tests (auto-manages server)
./tests/run_tests.sh
```

## Troubleshooting

### Port Already in Use

```bash
# Kill existing process on port 8001
lsof -ti:8001 | xargs kill -9

# Or use a different port
./scripts/run_test_server.sh --port 8002
```

### Test Server Won't Start

1. Check logs: `tail -50 logs/test_server.log`
2. Verify database exists: `./scripts/setup_test_database.sh`
3. Check dependencies: `pip install -r requirements.txt`
4. Verify .env file has correct database credentials

### Tests Failing

1. Check test server logs: `tail -50 logs/test_server.log`
2. Verify test database schema is up to date
3. Ensure no other services are using port 8001
4. Try restarting test server manually

### Database Issues

```bash
# Recreate test database
./scripts/setup_test_database.sh

# Check database connection
psql -h localhost -U melting -d melting_test -c "SELECT 1"
```

## Development Workflow

### Typical Workflow

```bash
# Terminal 1: Development server
./run_dev_server.sh

# Terminal 2: Run tests (automatically manages test server)
./tests/run_tests.sh --e2e
```

### Benefits

- ✅ Dev server runs on 8000, test server on 8001 - no conflicts
- ✅ Make code changes, dev server auto-reloads
- ✅ Run tests without stopping dev server
- ✅ Test database is isolated from dev database
- ✅ Tests always run in clean, predictable environment

## Configuration Comparison

### Development Server (`./run_dev_server.sh`)

```bash
Port: 8000
Database: melting (production/dev)
Hot Reload: Enabled (--reload)
Log Level: INFO (or DEBUG with --debug-logs)
Environment: development
Pool Size: 2 min / 2 max
```

### Test Server (`./scripts/run_test_server.sh`)

```bash
Port: 8001 (default, configurable)
Database: melting_test
Hot Reload: Disabled (no --reload)
Log Level: INFO (or DEBUG with --debug-logs)
Environment: test
Pool Size: 2 min / 2 max
```

## Advanced Usage

### Running Test Server on CI/CD

```bash
# Start test server in background
./scripts/run_test_server.sh > /dev/null 2>&1 &
TEST_SERVER_PID=$!

# Wait for server to be ready
sleep 3

# Run tests
./tests/run_tests.sh --e2e

# Stop server
kill $TEST_SERVER_PID
```

### Custom Test Configuration

```bash
# Override test base URL
export TEST_BASE_URL="http://localhost:9000"
./tests/run_tests.sh --e2e

# Use different database
export DATABASE_URL="postgresql://user:pass@host:5432/custom_test_db"
./scripts/run_test_server.sh
```

## Summary

The dual-server setup ensures:
1. **Development and testing are isolated**
2. **Tests run in predictable environment**
3. **No conflicts between dev and test servers**
4. **Automatic server management during test runs**
5. **Clear separation of concerns**

This mirrors the DataLinx approach and is considered best practice for web application testing.
