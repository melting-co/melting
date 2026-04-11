# Testing

## Quick Reference

```bash
./tests/run_tests.sh                                        # Run all tests
./tests/run_tests.sh --fast                                 # Unit tests only (fastest)
./tests/run_tests.sh --no-smoke                             # All except smoke tests
./tests/run_tests.sh --integration                          # Integration tests only
./tests/run_tests.sh --test test_companies_dao              # Specific test file
./tests/run_tests.sh --test test_companies_dao:test_create  # Specific function
./tests/run_tests.sh --coverage                             # With coverage

# Debugging (use both flags for full output)
./tests/run_tests.sh --test test_name --info-logs --test-output
```

## Test Database

Tests use `melting_test_v2` (separate from `melting_db_v2`).

```bash
./scripts/setup_test_database.sh  # Create/recreate test database
```

When you update the schema, run `setup_test_database.sh` to sync.

## Pytest Markers

Tests are categorized using markers defined in `pytest.ini`:

| Marker | Purpose | Speed |
|--------|---------|-------|
| `unit` | Pure logic tests - validation, data transformation, no DB | <10ms |
| `integration` | Database tests - DAOs, managers, routes with DB access | <500ms |
| `smoke` | External API tests - Apollo, Gmail, Scraper | Variable |
| `e2e` | End-to-end tests | Variable |
| `slow` | Long-running tests | Variable |

### Using Markers

```python
import pytest

@pytest.mark.unit
def test_validate_email():
    """Pure logic, no I/O."""
    assert is_valid_email("test@example.com")

@pytest.mark.integration
@pytest.mark.asyncio
async def test_create_company(clean_database):
    """Hits the database."""
    company = await companies_dao.create({"name": "Test"})
    assert company.name == "Test"

@pytest.mark.smoke
@pytest.mark.asyncio
async def test_apollo_enrichment(fake_api_server):
    """Calls external API (or fake server)."""
    result = await apollo_client.search("test")
    assert result is not None
```

### Running by Marker

```bash
pytest -m unit          # Only unit tests
pytest -m integration   # Only integration tests
pytest -m "not smoke"   # Everything except smoke tests
```

## Test Structure

```
tests/
├── unit/                           # Pure logic tests (no DB)
│   ├── test_event_bus.py
│   ├── test_capture_manager.py
│   ├── test_outreach_manager.py
│   └── ...
├── integration/                    # Database tests
│   ├── test_*_dao.py               # DAO tests
│   ├── test_*_manager.py           # Manager tests
│   ├── test_*_routes.py            # Route tests
│   └── ...
├── smoke/                          # External API tests
│   └── test_real_apis.py
├── fitness_functions/              # Architectural fitness tests
│   └── test_outreach_boundary.py   # Module import verification
├── fakeapi/                        # Fake API server infrastructure
├── conftest.py                     # Shared fixtures
└── run_tests.sh                    # Test runner
```

## Fitness Functions

Fitness functions verify architectural constraints at runtime. They test that modules can be imported without circular dependencies.

```bash
pytest tests/fitness_functions/ -v  # Run fitness tests
```

Static boundary enforcement (import rules) is handled by linters - see `scripts/lint_module_boundaries.py`.

## Writing Tests

### DAO Tests

```python
import pytest
from melting.core.dao.companies_dao import companies_dao

@pytest.mark.asyncio
async def test_create_company(clean_database):
    company = await companies_dao.create({
        "name": "Test Company",
        "domain": "testcompany.com",
    })

    assert company["name"] == "Test Company"
    assert company["domain"] == "testcompany.com"
```

### Manager Tests

```python
import pytest
from melting.core.job_tracking_manager import job_tracking_manager
from melting.core.exceptions import ValidationException

@pytest.mark.asyncio
async def test_track_job(test_user, test_job):
    tracking = await job_tracking_manager.track_job(
        user_id=test_user["id"],
        job_id=test_job["id"],
        status="saved",
    )

    assert tracking["job_id"] == test_job["id"]
    assert tracking["status"] == "saved"

@pytest.mark.asyncio
async def test_invalid_status_raises_error(test_user, test_job):
    with pytest.raises(ValidationException, match="Invalid status"):
        await job_tracking_manager.track_job(
            user_id=test_user["id"],
            job_id=test_job["id"],
            status="invalid_status",
        )
```

## Key Fixtures

### Database Fixtures

| Fixture | Purpose |
|---------|---------|
| `clean_database` | Truncates all tables before test |
| `test_user` | Creates test user |
| `test_company` | Creates test company |
| `test_job` | Creates test job (requires `test_company`) |
| `test_contact` | Creates test contact (requires `test_company`) |

### Outreach Fixtures

| Fixture | Purpose |
|---------|---------|
| `test_sequence` | Creates test sequence (requires `test_user`, `test_company`) |
| `test_template` | Creates test template (requires `test_user`) |
| `test_sequence_with_template` | Sequence with template-linked steps |

### Tracking Fixtures

| Fixture | Purpose |
|---------|---------|
| `tracked_job` | Creates tracked job (requires `test_user`, `test_job`) |
| `tracked_contact` | Creates tracked contact (requires `test_user`, `test_contact`) |

### Multi-User Fixtures

| Fixture | Purpose |
|---------|---------|
| `second_user` | Second user for isolation tests |
| `second_job` | Second job for multi-entity tests |
| `user_with_gmail` | User with Gmail OAuth configured |
| `contact_with_email` | Contact with verified email |
| `contact_without_email` | Contact without email (LinkedIn only) |

### HTTP & Mock Fixtures

| Fixture | Purpose |
|---------|---------|
| `client` | Async HTTP client (ASGI transport, no server needed) |
| `fake_api_server` | Fake external API server for smoke tests |
| `mock_channel_auth` | Mock channel authentication |
| `mock_channel_send` | Mock channel send operations |

## Debugging Failed Tests

### 1. Use debug flags

```bash
./tests/run_tests.sh --test test_name --info-logs --test-output
```

### 2. Check server logs

```bash
tail -50 logs/test_server.log
```

### 3. Common Issues

| Issue | Solution |
|-------|----------|
| Fixture not found | Check fixture dependencies |
| Missing await | Add `await` before async calls |
| Wrong database | Tests use `melting_test_v2` |
| Stale schema | Run `./scripts/setup_test_database.sh` |

## Test Philosophy

**A good test proves the system behaves correctly. A bad test proves the code was written.**

Tests should verify **observable behavior** — what the system does, not how it does it. If you can refactor the internals without breaking any test, your tests are testing the right thing.

Before writing a test, ask: **"If the code had a bug, would this test catch it?"**

### What NOT to Test

- Don't assert mocks were called — assert the *result* instead
- Don't test framework behavior (Pydantic validation, FastAPI routing)
- Don't test getters/setters unless they have logic
- Don't test private methods directly — test through the public interface

## Best Practices

- Use `clean_database` fixture for clean state
- Each test should set up its own data via fixtures
- Test error cases, not just happy paths
- Always use `@pytest.mark.asyncio` decorator
- Always `await` async functions
