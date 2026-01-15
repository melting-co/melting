# Melting Testing Guide

## Quick Reference

```bash
./tests/run_tests.sh                                        # Run all tests
./tests/run_tests.sh --integration                          # Integration tests only
./tests/run_tests.sh --test test_companies_dao              # Specific test file
./tests/run_tests.sh --test test_companies_dao:test_create  # Specific test function
./tests/run_tests.sh --coverage                             # With coverage report

# Debugging (use both flags for full output)
./tests/run_tests.sh --test test_name --info-logs --test-output
```

---

## Test Database

Tests use `melting_test_v2` (separate from `melting_db`) to protect development data.

```bash
./scripts/setup_test_database.sh  # Create/recreate test database
```

When you update the schema, run `setup_test_database.sh` to sync.

---

## Test Structure

All tests are integration tests that run against the real database (no mocking of DAOs).

```
tests/
├── integration/                    # All tests
│   ├── test_*_dao.py               # DAO tests
│   ├── test_*_manager.py           # Manager tests
│   ├── test_template_renderer.py   # Utility tests
│   ├── test_auth_utils.py          # Auth utility tests
│   └── test_spa_routing.py         # SPA routing tests
├── conftest.py                     # Shared fixtures
└── run_tests.sh                    # Test runner
```

---

## Writing Tests

Use pytest fixtures from `conftest.py` for test data setup.

### DAO Tests

```python
import pytest
from melting.core.dao.companies_dao import companies_dao

@pytest.mark.asyncio
async def test_create_company(clean_database):
    """Test creating a company"""
    company = await companies_dao.create({
        "name": "Test Company",
        "domain": "testcompany.com",
    })

    assert company.name == "Test Company"
    assert company.domain == "testcompany.com"

@pytest.mark.asyncio
async def test_get_company_by_id(test_company):
    """test_company fixture provides pre-created company"""
    company = await companies_dao.get_by_id(test_company.id)

    assert company is not None
    assert company.name == "Test Company"
```

### Manager Tests

```python
import pytest
from melting.core.job_tracking_manager import job_tracking_manager
from melting.core.exceptions import ValidationException

@pytest.mark.asyncio
async def test_track_job(test_user, test_job):
    """Test tracking a job"""
    tracking = await job_tracking_manager.track_job(
        user_id=test_user.id,
        job_id=test_job.id,
        status="saved",
    )

    assert tracking["job_id"] == test_job.id
    assert tracking["status"] == "saved"

@pytest.mark.asyncio
async def test_track_job_invalid_status(test_user, test_job):
    """Test validation error on invalid status"""
    with pytest.raises(ValidationException, match="Invalid status"):
        await job_tracking_manager.track_job(
            user_id=test_user.id,
            job_id=test_job.id,
            status="invalid_status",
        )
```

### HTTP Client Tests

Use the `client` fixture to test API endpoints directly (no running server needed).

```python
import pytest

@pytest.mark.asyncio
async def test_spa_routing(client):
    """Test SPA routes return index.html"""
    response = await client.get("/app/dashboard")

    assert response.status_code == 200
```

---

## Fixtures

### Database Fixtures

| Fixture | Purpose | Dependencies |
|---------|---------|--------------|
| `clean_database` | Truncates all tables before test | None |
| `test_user` | Creates test user (admin, email: test@example.com) | `clean_database` |
| `second_user` | Creates second user for permission tests | `clean_database` |
| `test_company` | Creates test company | `clean_database` |
| `test_job` | Creates test job | `test_company` |
| `second_job` | Creates second job | `test_company` |
| `test_contact` | Creates test contact | `test_company` |
| `contact_with_email` | Contact with email for sending tests | `test_company` |
| `contact_without_email` | Contact without email for error tests | `test_company` |

### Tracking Fixtures

| Fixture | Purpose | Dependencies |
|---------|---------|--------------|
| `tracked_job` | Creates tracked job for status tests | `test_user`, `test_job` |

### Outreach Fixtures

| Fixture | Purpose | Dependencies |
|---------|---------|--------------|
| `test_template` | Creates email template | `test_user` |
| `existing_template` | Template for update/delete tests | `test_user` |
| `test_sequence` | Creates sequence (no templates on steps) | `test_user`, `test_company` |
| `test_sequence_with_template` | Sequence with templates (for enrollment) | `test_user`, `test_company`, `test_template` |
| `user_with_gmail` | User with Gmail OAuth connected | `test_user` |
| `existing_draft` | Draft message for send/update tests | `user_with_gmail`, `contact_with_email` |
| `sent_message` | Sent message for query tests | `user_with_gmail`, `contact_with_email` |

### HTTP Fixtures

| Fixture | Purpose |
|---------|---------|
| `client` | Async HTTP client (uses ASGI transport, no server needed) |

---

## Debugging Failed Tests

### 1. Use debug flags

```bash
./tests/run_tests.sh --test test_name --info-logs --test-output
```

- `--info-logs`: Application logs (DB queries, API calls)
- `--test-output`: Test print statements

### 2. Check server logs

```bash
tail -50 logs/test_server.log
```

### 3. Check database state

```bash
psql -h localhost -U melting -d melting_test_v2
```

### Common Issues

| Issue | Solution |
|-------|----------|
| Fixture not found | Check fixture dependencies (e.g., `test_job` requires `test_company`) |
| Missing await | Add `await` before async calls |
| Wrong database | Tests use `melting_test_v2`, not `melting_db` |
| Stale schema | Run `./scripts/setup_test_database.sh` |

---

## Coverage

```bash
./tests/run_tests.sh --coverage
open htmlcov/index.html  # View HTML report
```

---

## Best Practices

### Test Isolation
- Use `clean_database` fixture to ensure clean state
- Don't rely on data from other tests
- Each test should set up its own data via fixtures

### Fixture Dependencies
- Chain fixtures for complex setups (e.g., `test_job` depends on `test_company`)
- Use specific fixtures for specific test scenarios

### Test Organization
- One assertion focus per test
- Descriptive test names: `test_track_job_with_invalid_status_raises_validation_error`
- Test error cases, not just happy paths
- Don't hardcode IDs or timestamps

### Async Testing
- Always use `@pytest.mark.asyncio` decorator
- Always `await` async functions
- Use `async def` for test functions
