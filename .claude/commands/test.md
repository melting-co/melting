# Test Runner

Run the test suite for Melting.io.

## Setup

Before running tests, activate the virtual environment from the project root:

```bash
source venv/bin/activate
```

Always run tests from the **root directory** (`/Users/daviscohen/projects/melting`).

## Commands

### Run All Tests
```bash
./tests/run_tests.sh
```

### Run by Test Type
```bash
./tests/run_tests.sh --module     # Module tests only (~6s)
./tests/run_tests.sh --e2e        # E2E tests only (~55s)
```

### Run Specific Tests
When a particular test is failing, run it in isolation to debug:

```bash
./tests/run_tests.sh --test test_job_manager              # Specific file
./tests/run_tests.sh --test test_job_manager:test_create  # Specific function
```

### Debug Flags
For full output when debugging failures:

```bash
./tests/run_tests.sh --test test_name --info-logs --test-output
```

- `--info-logs`: Shows application logs (DB queries, API calls)
- `--test-output`: Shows test print statements and timing

### Coverage
```bash
./tests/run_tests.sh --coverage
```

## Checking for Errors

**CRITICAL: Always check `logs/test_server.log` when tests fail!**

This file contains:
- Application errors and stack traces
- Database query logs
- HTTP request/response logs
- Initialization errors

```bash
# View recent errors
tail -100 logs/test_server.log

# Search for errors
grep -i "error\|exception\|traceback" logs/test_server.log | tail -50

# Watch logs in real-time while tests run
tail -f logs/test_server.log
```

## Debugging Strategy

1. **Run the failing test in isolation** - Don't run the full suite when debugging
2. **Check `logs/test_server.log`** - Most errors are logged here with full context
3. **Use debug flags** - Add `--info-logs --test-output` for verbose output
4. **Check database state** if needed:
   ```bash
   psql -h localhost -U melting -d melting_test
   ```

## Test Database

Tests use `melting_test` (separate from `melting_db`). If schema changes:

```bash
./scripts/setup_test_database.sh
```

## VCR Cassettes (External APIs)

Re-record cassettes when external APIs change:

```bash
./tests/run_tests.sh --e2e --rerecord
```

## Common Issues

| Issue | Solution |
|-------|----------|
| Tests can't connect to DB | Check PostgreSQL is running, run `setup_test_database.sh` |
| VCR cassette mismatch | Re-record with `--rerecord` |
| Import errors | Ensure venv is activated |
| Stale test data | Run `setup_test_database.sh` to reset |
