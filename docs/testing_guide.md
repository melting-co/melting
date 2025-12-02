# Melting.io Testing Guide

## Quick Reference

```bash
./tests/run_tests.sh              # Run all tests
./tests/run_tests.sh --module     # Module tests only (fast, ~6s)
./tests/run_tests.sh --e2e        # E2E tests only (~55s)
./tests/run_tests.sh --test test_job_manager              # Specific file
./tests/run_tests.sh --test test_job_manager:test_create  # Specific function
./tests/run_tests.sh --coverage   # With coverage report
./tests/run_tests.sh --e2e --rerecord  # Re-record VCR cassettes

# Debugging (use both flags for full output)
./tests/run_tests.sh --test test_name --info-logs --test-output
```

---

## Test Database

Tests use `melting_test` (separate from `melting_db`) to protect development data.

```bash
./scripts/setup_test_database.sh  # Create/recreate test database
```

The test runner auto-creates `melting_test` if missing. When you update the schema, run `setup_test_database.sh` to sync.

---

## Test Types

| Type | Location | Database | Speed | Purpose |
|------|----------|----------|-------|---------|
| Module | `tests/module/` | Mocked (or `clean_database` fixture) | ~6s | Test business logic in isolation |
| E2E | `tests/e2e/` | `melting_test` | ~55s | Test complete workflows via HTTP |

---

## Writing Module Tests

Mock all external dependencies. Use `clean_database` fixture only for DAO tests.

```python
import pytest
from unittest.mock import AsyncMock, patch

@pytest.mark.asyncio
async def test_create_job():
    """Test creating a job via manager"""
    with patch('melting.core.dao.companies_dao') as mock_companies_dao:
        with patch('melting.core.dao.jobs_dao') as mock_jobs_dao:
            mock_companies_dao.get_by_id = AsyncMock(return_value=mock_company)
            mock_jobs_dao.create = AsyncMock(return_value=mock_job)

            job = await job_manager.create_job(
                company_id="test-id",
                title="Engineer",
                application_url="https://test.com/jobs/1"
            )

            assert job["title"] == "Engineer"
            mock_jobs_dao.create.assert_called_once()

@pytest.mark.asyncio
async def test_validation():
    """Test validation raises exception"""
    with pytest.raises(ValidationException, match="title is required"):
        await job_manager.create_job(company_id="id", title="", ...)
```

**DAO tests with real database:**
```python
@pytest.mark.asyncio
async def test_jobs_dao_create(clean_database):
    """clean_database fixture truncates tables before test"""
    job = await jobs_dao.create({"title": "Engineer", ...})
    assert job.title == "Engineer"
```

---

## Writing E2E Tests

Use the `test_runner` fixture for pre-configured environment and structured logging.

```python
import time

async def test_create_job(test_runner):
    """Test creating a job via API"""
    test_runner.print_if_not_progress("\n Testing job creation")
    start = time.time()

    # Use pre-configured resources
    response = await test_runner.authenticated_client.post(
        f"{test_runner.base_url}/api/jobs",
        json={
            "company_id": test_runner.base_company_id,  # Already exists!
            "title": "Backend Engineer",
            ...
        }
    )

    success = response.status_code == 200
    test_runner.log_test("Job Creation", success, "Created job", time.time() - start)

    if not success:
        return

    assert response.json()["status"] == "success"
```

### Test Runner Resources

| Resource | Access |
|----------|--------|
| Base company | `test_runner.base_company_id` |
| Base jobs (4) | `test_runner.base_jobs[0..3]` |
| Base contacts (3) | `test_runner.base_contacts[0..2]` |
| HTTP client | `test_runner.authenticated_client` |
| Base URL | `test_runner.base_url` |

### VCR for External APIs

Record external API calls to avoid hitting real APIs:

```python
import vcr

my_vcr = vcr.VCR(
    cassette_library_dir='tests/e2e/cassettes',
    filter_headers=['authorization', 'X-Api-Key'],  # Don't record secrets!
)

@my_vcr.use_cassette('test_apollo_search.yaml')
async def test_apollo_integration(test_runner):
    # First run records, subsequent runs replay
    response = await test_runner.authenticated_client.post("/api/apollo/search", ...)
```

Re-record cassettes when APIs change: `./tests/run_tests.sh --e2e --rerecord`

---

## Fixtures

| Fixture | Purpose | Use In |
|---------|---------|--------|
| `clean_database` | Truncates tables before test | Module (DAO tests only) |
| `test_user` | Provides test user (testuser/testpass123) | Module |
| `auth_token` | Provides JWT token | E2E |
| `http_client` | Unauthenticated HTTP client | E2E |
| `authenticated_client` | HTTP client with Bearer token | E2E |
| `test_runner` | Pre-configured environment + helpers | E2E (recommended) |

---

## Debugging Failed Tests

### 1. Use debug flags

```bash
./tests/run_tests.sh --test test_name --info-logs --test-output
```

- `--info-logs`: Application logs (DB queries, API calls)
- `--test-output`: Test print statements, timing

### 2. Check server logs

```bash
tail -50 logs/test_server.log
```

### 3. Check database state

```bash
psql -h localhost -U melting -d melting_test  # Test database
```

### Common Issues

| Issue | Solution |
|-------|----------|
| Mock not working | Add `AsyncMock(return_value=...)` |
| Missing await | Add `await` before async calls |
| VCR cassette mismatch | Re-record with `--rerecord` |
| Wrong database | Tests use `melting_test`, not `melting_db` |

---

## Coverage

```bash
./tests/run_tests.sh --coverage
open htmlcov/index.html  # View HTML report
```

**Targets**: Critical paths 100%, Business logic 95%+, Overall 90%+

---

## Best Practices

### Module Tests
- Mock all DAOs and external services
- Use `clean_database` only for DAO tests
- Test validation and error cases

### E2E Tests
- Use `test_runner` fixture (pre-configured environment)
- Use `unique_name()` for test data isolation
- Use VCR cassettes for external APIs
- Filter sensitive headers in cassettes

### General
- One assertion focus per test
- Descriptive test names: `test_create_job_with_invalid_company_id`
- Test error cases, not just happy paths
- Don't hardcode IDs or timestamps
