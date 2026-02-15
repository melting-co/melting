# Melting Test Suite

This document provides an overview of the Melting test architecture. For detailed fixture documentation and examples, see [guides/testing_guide.md](../guides/testing_guide.md).

## Test Categories

The test suite has three distinct categories, each serving a different purpose:

| Category | Location | Database | External APIs | When to Run |
|----------|----------|----------|---------------|-------------|
| **Integration** | `tests/integration/` | Real (melting_test_v2) | None | Every PR, local dev |
| **Connector** | `tests/integration/connectors/` | None | Fake API server | Every PR, local dev |
| **Smoke** | `tests/smoke/` | None | Real APIs | Manual, pre-deploy |

```
tests/
├── integration/                    # DAO & Manager tests (real DB)
│   ├── test_*_dao.py               # Data access layer tests
│   ├── test_*_manager.py           # Business logic tests
│   └── connectors/                 # Connector tests (fake API)
│       ├── test_apollo_client.py
│       └── test_scraper_client.py
├── smoke/                          # Real API tests
│   └── test_real_apis.py
├── fakeapi/                        # Mock API server
│   ├── server.py
│   ├── routes/
│   │   ├── apollo.py
│   │   └── scraper.py
│   └── fixtures/
│       └── apollo_responses.py
├── conftest.py                     # Shared fixtures
└── run_tests.sh                    # Test runner script
```

---

## 1. Integration Tests

**Purpose**: Test DAOs and Managers against a real PostgreSQL database.

These tests verify:
- Database queries work correctly
- Business logic in managers
- Data validation
- Error handling

**Database**: Uses `melting_test_v2` (separate from development `melting_db`).

### Running Integration Tests

```bash
# All integration tests
./tests/run_tests.sh --integration

# Specific test file
./tests/run_tests.sh --test test_companies_dao

# Specific test function
./tests/run_tests.sh --test test_companies_dao:test_create

# With debug output
./tests/run_tests.sh --test test_name --info-logs --test-output
```

### Setup

```bash
# Create/reset test database
./scripts/setup_test_database.sh
```

### Key Fixtures

| Fixture | Purpose |
|---------|---------|
| `clean_database` | Truncates all tables before test |
| `test_user` | Creates admin test user |
| `test_company` | Creates test company |
| `test_job` | Creates test job (depends on `test_company`) |
| `client` | HTTP client for endpoint tests (ASGI transport, no server) |

See [guides/testing_guide.md](../guides/testing_guide.md) for full fixture documentation.

---

## 2. Connector Tests (Fake API)

**Purpose**: Test HTTP client code (ApolloClient, ScraperClient) without hitting real APIs.

These tests verify:
- Request serialization
- Response parsing
- Error handling (rate limits, auth failures, timeouts)
- API contract compliance

**No database required** - these only test the HTTP layer.

### The Fake API Server

A lightweight FastAPI server that mocks external APIs:

```
tests/fakeapi/
├── server.py           # FastAPI app on port 4001
├── routes/
│   ├── apollo.py       # Mock Apollo endpoints
│   └── scraper.py      # Mock Scraper endpoints
└── fixtures/
    └── apollo_responses.py  # Realistic response data
```

**Endpoints**:
- `/health` - Health check
- `/apollo/api/v1/*` - Apollo API endpoints
- `/scraper/*` - Scraper microservice endpoints

**Magic Triggers**: Use special strings to trigger error scenarios:

| Trigger | Effect | Example |
|---------|--------|---------|
| `__rate_limit__` | Returns 429 | `domain="__rate_limit__.com"` |
| `__error__` | Returns 500 | `domain="__error__.com"` |
| `__timeout__` | Delays 60s | `domain="__timeout__.com"` |
| `__not_found__` | Returns 404 | `domain="__not_found__.com"` |
| `__auth_fail__` | Returns 401 | `domain="__auth_fail__.com"` |
| `__duplicate__` | Returns `is_duplicate=True` | `domain="__duplicate__.com"` |

### Running Connector Tests

```bash
# Run all connector tests (server starts automatically via fixture)
pytest tests/integration/connectors/ -v

# Run just Apollo tests
pytest tests/integration/connectors/test_apollo_client.py -v

# Run just Scraper tests
pytest tests/integration/connectors/test_scraper_client.py -v
```

### How It Works

1. The `fake_api_server` fixture (session-scoped) starts the server automatically
2. Environment variables are set to point clients at the fake server
3. Tests run against the fake API
4. Server shuts down when tests complete

The fixture in `tests/conftest.py` handles:
- Starting server subprocess
- Health check polling
- Environment variable setup
- Cleanup on completion or crash

### Manual Server Testing

```bash
# Start server manually (for debugging)
python -m tests.fakeapi.server

# In another terminal, test endpoints
curl http://localhost:4001/health
curl -X POST http://localhost:4001/apollo/api/v1/mixed_companies/search \
  -H "Content-Type: application/json" \
  -H "X-Api-Key: test-api-key" \
  -d '{"q_organization_name": "Stripe"}'
```

---

## 3. Smoke Tests

**Purpose**: Verify real third-party APIs are stable and our integration works.

These tests:
- Make real API calls (costs money)
- Verify response structures match expectations
- Catch breaking API changes

**Run manually** before deployments or when investigating issues.

### Running Smoke Tests

```bash
# Locally (requires real API keys in environment)
RUN_SMOKE_TESTS=true pytest tests/smoke/ -v

# Via GitHub Actions (manual trigger)
# Go to: Actions → Smoke Tests → Run workflow
```

### Required Environment Variables

```bash
APOLLO_API_KEY=<real-key>
SCRAPER_SERVICE_URL=<real-url>
SCRAPER_AUTH_TOKEN=<real-token>
```

### What Gets Tested

- Apollo company search endpoint
- Apollo organization enrich endpoint
- Apollo people search endpoint
- Scraper service health check

Each test makes minimal requests (1-2) to control costs.

---

## CI Integration

### Pull Request Checks (`.github/workflows/ci.yml`)

On every PR, the CI runs:
1. **Lint** - Ruff, Bandit, Semgrep, custom linters
2. **Test** - All tests including connector tests with fake API

The fake API server starts automatically via pytest fixture.

### Smoke Tests (`.github/workflows/smoke-tests.yml`)

Manual workflow for real API verification:
- Triggered via GitHub Actions UI (`workflow_dispatch`)
- Uses secrets for real API keys
- Run before major deployments

---

## Debugging

### Check Logs

```bash
# Test server logs
tail -50 logs/test_server.log

# Fake API server logs
tail -50 logs/fakeapi.log
```

### Debug Flags

```bash
# Full debug output
./tests/run_tests.sh --test test_name --info-logs --test-output

# Short traceback
pytest tests/... -v --tb=short
```

### Common Issues

| Issue | Solution |
|-------|----------|
| Fake API server won't start | Check if port 4001 is in use: `lsof -i :4001` |
| "Database does not exist" | Run `./scripts/setup_test_database.sh` |
| Smoke tests skipped | Set `RUN_SMOKE_TESTS=true` |
| Fixture not found | Check fixture dependencies in conftest.py |

---

## Adding New Tests

### New DAO/Manager Test

1. Add test file to `tests/integration/`
2. Use appropriate fixtures (`clean_database`, `test_user`, etc.)
3. Follow async patterns (`async def`, `await`)

### New Connector Test

1. Add test to `tests/integration/connectors/`
2. The `fake_api_server` fixture auto-applies
3. Add mock endpoint to `tests/fakeapi/routes/` if needed
4. Use magic triggers for error scenarios

### New Smoke Test

1. Add test to `tests/smoke/`
2. Use `@pytest.mark.smoke` decorator
3. Keep API calls minimal (1-2 per test)
4. Verify response structure, not specific values
