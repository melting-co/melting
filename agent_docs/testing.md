# Testing

## Quick Reference

```bash
./tests/run_tests.sh                                        # Run all tests
./tests/run_tests.sh --integration                          # Integration tests only
./tests/run_tests.sh --test test_companies_dao              # Specific test file
./tests/run_tests.sh --test test_companies_dao:test_create  # Specific function
./tests/run_tests.sh --coverage                             # With coverage

# Debugging (use both flags for full output)
./tests/run_tests.sh --test test_name --info-logs --test-output
```

## Test Database

Tests use `melting_test_v2` (separate from `melting_db`).

```bash
./scripts/setup_test_database.sh  # Create/recreate test database
```

When you update the schema, run `setup_test_database.sh` to sync.

## Test Structure

All tests are integration tests that run against the real database.

```
tests/
├── integration/                    # All tests
│   ├── test_*_dao.py               # DAO tests
│   ├── test_*_manager.py           # Manager tests
│   └── ...
├── conftest.py                     # Shared fixtures
└── run_tests.sh                    # Test runner
```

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

### Tracking Fixtures

| Fixture | Purpose |
|---------|---------|
| `tracked_job` | Creates tracked job (requires `test_user`, `test_job`) |

### HTTP Fixtures

| Fixture | Purpose |
|---------|---------|
| `client` | Async HTTP client (ASGI transport, no server needed) |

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

## Best Practices

- Use `clean_database` fixture for clean state
- Each test should set up its own data via fixtures
- Test error cases, not just happy paths
- Always use `@pytest.mark.asyncio` decorator
- Always `await` async functions
