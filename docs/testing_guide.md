# Melting.io Testing Guide

> **Complete guide to writing and running tests in the Melting.io codebase**

---

## Table of Contents

1. [Testing Philosophy](#testing-philosophy)
2. [Test Types](#test-types)
3. [Running Tests](#running-tests)
4. [Writing Module Tests](#writing-module-tests)
5. [Writing E2E Tests](#writing-e2e-tests)
6. [Test Fixtures](#test-fixtures)
7. [VCR Cassette Management](#vcr-cassette-management)
8. [Test Data Patterns](#test-data-patterns)
9. [Debugging Failed Tests](#debugging-failed-tests)
10. [Coverage Reporting](#coverage-reporting)
11. [Best Practices](#best-practices)

---

## Testing Philosophy

Melting.io uses a **two-tier testing strategy**:

1. **Module Tests** (Unit Tests): Fast, isolated tests that mock all external dependencies
2. **E2E Tests** (End-to-End Tests): Integration tests that test complete workflows with real HTTP calls

### Why Two Test Types?

**Module Tests:**
- ✅ **Fast**: Run in ~6 seconds
- ✅ **Isolated**: No database, no HTTP, no external services
- ✅ **Focused**: Test business logic in managers
- ✅ **Reliable**: No flakiness from external services

**E2E Tests:**
- ✅ **Realistic**: Test complete workflows as users would use them
- ✅ **Integration**: Verify all layers work together (API → Manager → DAO → Database)
- ✅ **Confidence**: Catch integration bugs that unit tests miss
- ✅ **VCR Cached**: External API calls recorded and replayed for speed

### Testing Pyramid

```
         /\
        /  \  E2E Tests (11 files)
       /____\  - Test complete workflows
      /      \ - Use VCR for external APIs
     /        \ - Run against test server
    /__________\
   /            \
  /              \ Module Tests (23 files)
 /                \ - Test individual components
/____________________\ - Mock all dependencies
                      - Fast and isolated
```

**Ratio**: ~70% module tests, ~30% E2E tests

---

## Test Types

### Module Tests (`tests/module/`)

**Purpose**: Test individual components (Managers, DAOs, Utilities) in isolation

**Characteristics**:
- Mock all DAO calls using `AsyncMock`
- No database access
- No HTTP calls
- No external services
- Fast execution (~6 seconds for all module tests)

**Example Files**:
- `test_job_manager.py` - Tests JobManager business logic
- `test_company_manager.py` - Tests CompanyManager business logic
- `test_scraping_manager.py` - Tests ScrapingManager logic
- `test_jobs_dao.py` - Tests JobsDAO (uses clean_database fixture)
- `test_domain_finder.py` - Tests utility functions

### E2E Tests (`tests/e2e/`)

**Purpose**: Test complete workflows with real HTTP calls

**Characteristics**:
- Real HTTP calls to test server (port 8001)
- Real database access (melting_db with test user isolation)
- VCR cassettes for external APIs (Apollo, OpenAI)
- Test complete user workflows
- Slower execution (~55 seconds for all E2E tests)

**Example Files**:
- `test_auth_flow.py` - Login/signup workflows
- `test_jobs_flow.py` - Job creation and search workflows
- `test_apollo_integration.py` - Apollo API integration workflows
- `test_company_scraping.py` - Company scraping workflows

---

## Running Tests

### Quick Reference

```bash
# Run all tests (module + e2e)
./tests/run_tests.sh

# Run module tests only (fast)
./tests/run_tests.sh --module

# Run E2E tests only
./tests/run_tests.sh --e2e

# Run specific test file
./tests/run_tests.sh --module --test test_job_manager

# Run specific test function
./tests/run_tests.sh --module --test test_job_manager:test_create_job

# Run with coverage report
./tests/run_tests.sh --coverage

# Run with verbose output
./tests/run_tests.sh --verbose

# Re-record VCR cassettes (E2E tests)
./tests/run_tests.sh --e2e --rerecord

# Debugging flags (use when tests fail)
./tests/run_tests.sh --e2e --test test_name --info-logs      # Show detailed logs
./tests/run_tests.sh --e2e --test test_name --test-output    # Show test output
./tests/run_tests.sh --e2e --test test_name --info-logs --test-output  # Both (recommended)
```

### Test Runner Features

The `./tests/run_tests.sh` script provides:

1. **Automatic test server management** (starts/stops test server for E2E tests)
2. **Selective test execution** (module-only, e2e-only, or specific tests)
3. **Coverage reporting** (with HTML output)
4. **VCR cassette re-recording** (for updating external API responses)
5. **Verbose mode** (detailed output for debugging)
6. **Clean environment** (sets correct environment variables)

### Environment Variables

The test runner automatically sets:

```bash
ENVIRONMENT=test              # Test mode
DATABASE_URL=postgresql://... # Test database
LOG_LEVEL=ERROR              # Quiet logs during tests
VCR_RECORD_MODE=once         # Record VCR cassettes once, replay forever
TEST_BASE_URL=http://localhost:8001  # Test server URL
```

### Test Server

E2E tests require a running server on port 8001:

**Automatic** (Recommended):
```bash
# Test runner automatically starts/stops server
./tests/run_tests.sh --e2e
```

**Manual**:
```bash
# Start test server manually
./scripts/run_test_server.sh

# Run E2E tests
./tests/run_tests.sh --e2e
```

See [TEST_SERVER_GUIDE.md](../tests/TEST_SERVER_GUIDE.md) for details.

---

## Writing Module Tests

### Basic Structure

```python
"""Module tests for XyzManager"""
import pytest
from unittest.mock import AsyncMock, patch
from melting.core.xyz import xyz_manager
from melting.core.dao.models import XyzModel
from melting.core.exceptions import ValidationException


@pytest.mark.asyncio
async def test_example():
    """Test description"""
    # Arrange: Set up mocks
    with patch('melting.core.dao.xyz_dao') as mock_dao:
        mock_dao.method = AsyncMock(return_value=expected_result)

        # Act: Call manager
        result = await xyz_manager.method(args)

        # Assert: Verify results
        assert result["key"] == "expected_value"
        mock_dao.method.assert_called_once_with(args)
```

### Mocking Patterns

#### 1. Mocking DAO Methods

```python
from unittest.mock import AsyncMock, patch

@pytest.mark.asyncio
async def test_create_job():
    """Test creating a job via manager"""
    # Mock company
    mock_company = Company(
        id="test-company-id",
        name="Test Company",
        created_at=datetime.now(),
        updated_at=datetime.now()
    )

    # Mock job that will be created
    mock_job = Job(
        id="test-job-id",
        company_id="test-company-id",
        title="Software Engineer",
        created_at=datetime.now(),
        updated_at=datetime.now()
    )

    with patch('melting.core.dao.companies_dao') as mock_companies_dao:
        with patch('melting.core.dao.jobs_dao') as mock_jobs_dao:
            # Setup mocks
            mock_companies_dao.get_by_id = AsyncMock(return_value=mock_company)
            mock_jobs_dao.create = AsyncMock(return_value=mock_job)

            # Call manager
            job = await job_manager.create_job(
                company_id="test-company-id",
                title="Software Engineer",
                application_url="https://test.com/jobs/1"
            )

            # Assertions
            assert job["title"] == "Software Engineer"
            assert job["company_id"] == "test-company-id"

            # Verify DAO was called
            mock_companies_dao.get_by_id.assert_called_once_with("test-company-id")
            mock_jobs_dao.create.assert_called_once()
```

#### 2. Testing Validation

```python
@pytest.mark.asyncio
async def test_create_job_validation():
    """Test job creation validation"""
    with patch('melting.core.dao.companies_dao') as mock_companies_dao:
        mock_companies_dao.get_by_id = AsyncMock(return_value=mock_company)

        # Missing title
        with pytest.raises(ValidationException, match="title is required"):
            await job_manager.create_job(
                company_id="test-company-id",
                title="",  # Invalid!
                application_url="https://test.com/jobs/1"
            )
```

#### 3. Testing Error Handling

```python
@pytest.mark.asyncio
async def test_create_job_invalid_company():
    """Test creating job with invalid company ID"""
    with patch('melting.core.dao.companies_dao') as mock_companies_dao:
        # Mock get_by_id to return None (company not found)
        mock_companies_dao.get_by_id = AsyncMock(return_value=None)

        with pytest.raises(ValidationException, match="Invalid company ID"):
            await job_manager.create_job(
                company_id="00000000-0000-0000-0000-000000000000",
                title="Engineer",
                application_url="https://test.com/jobs/1"
            )
```

### Testing DAOs (with Database)

For DAO tests, use the `clean_database` fixture:

```python
@pytest.mark.asyncio
async def test_jobs_dao_create(clean_database):
    """Test creating a job in database"""
    from melting.core.dao import jobs_dao, companies_dao

    # Create company first (foreign key requirement)
    company = await companies_dao.create({
        "name": "Test Company",
        "website": "https://test.com"
    })

    # Create job
    job = await jobs_dao.create({
        "company_id": company.id,
        "title": "Engineer",
        "application_url": "https://test.com/jobs/1"
    })

    # Assertions
    assert job.title == "Engineer"
    assert job.company_id == company.id
```

**Important**: The `clean_database` fixture truncates tables before each test, ensuring isolation.

---

## Writing E2E Tests

### Basic Structure

```python
"""E2E tests for xyz workflow"""
import pytest
import vcr
from .test_helpers import unique_name

# Configure VCR for external API calls
my_vcr = vcr.VCR(
    cassette_library_dir='tests/e2e/cassettes',
    record_mode=os.getenv('VCR_RECORD_MODE', 'once'),
    match_on=['uri', 'method'],
    filter_headers=['authorization', 'X-Api-Key'],  # Don't record API keys!
)


@my_vcr.use_cassette('test_example.yaml')
async def test_example_workflow(authenticated_client):
    """Test complete workflow"""
    # 1. Create resource
    response = await authenticated_client.post(
        "/api/resources",
        json={"name": unique_name("Example")}
    )

    # 2. Verify response
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "success"

    # 3. Verify database updated
    resource_id = data["data"]["id"]
    response = await authenticated_client.get(f"/api/resources/{resource_id}")
    assert response.status_code == 200
```

### Using HTTP Clients

#### Unauthenticated Client

```python
async def test_public_endpoint(http_client):
    """Test public endpoint (no auth required)"""
    response = await http_client.get("/health")
    assert response.status_code == 200
```

#### Authenticated Client

```python
async def test_protected_endpoint(authenticated_client):
    """Test protected endpoint (auth required)"""
    response = await authenticated_client.get("/api/jobs")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "success"
```

### Testing Complete Workflows

```python
@my_vcr.use_cassette('test_complete_company_workflow.yaml')
async def test_complete_company_workflow(authenticated_client):
    """Test complete workflow: create → enrich → fetch jobs"""
    # 1. Create company
    response = await authenticated_client.post(
        "/api/companies",
        json={
            "name": unique_name("Anthropic"),
            "website": "https://anthropic.com",
            "domain": "anthropic.com"
        }
    )
    assert response.status_code == 200
    company_id = response.json()["data"]["id"]

    # 2. Enrich company (Apollo API call - recorded by VCR)
    response = await authenticated_client.post(
        f"/api/companies/{company_id}/enrich-apollo"
    )
    assert response.status_code == 200
    assert response.json()["status"] == "success"

    # 3. Fetch jobs (Apollo API call - recorded by VCR)
    response = await authenticated_client.post(
        f"/api/companies/{company_id}/fetch-apollo-jobs"
    )
    assert response.status_code == 200

    # 4. Verify complete data
    response = await authenticated_client.get(f"/api/companies/{company_id}")
    company = response.json()["data"]
    assert company["apollo_organization_id"] is not None
```

### Test Runner Pattern (Recommended)

**The test runner pattern is the RECOMMENDED approach for writing E2E tests.**

Instead of creating resources from scratch in every test, use the `test_runner` fixture which provides:
- Pre-configured environment (company, jobs, contacts)
- Structured logging with timing
- Helper methods for common operations
- Restore to known state for fast isolation

#### Basic Pattern

```python
import time

async def test_feature(test_runner):
    """Test using the test runner pattern"""
    test_runner.print_if_not_progress("\n🧪 Testing feature")
    start = time.time()

    # Use pre-configured resources (no setup needed!)
    company_id = test_runner.base_company_id
    job_id = test_runner.base_jobs[0]

    # Test the feature
    response = await test_runner.authenticated_client.post(
        f"{test_runner.base_url}/api/endpoint",
        json={"data": "value"}
    )

    # Structured logging with timing
    success = response.status_code == 200
    test_runner.log_test(
        "Feature Test",
        success,
        "Description" if success else f"Failed: {response.status_code}",
        time.time() - start
    )

    # Early return on failure (DataLinx pattern)
    if not success:
        return

    # Assertions
    assert response.status_code == 200
```

#### Why Use Test Runner?

**Before (Old Pattern):**
```python
async def test_create_job(authenticated_client):
    # Create company (repeated in every test!)
    company_response = await authenticated_client.post(
        "/api/companies",
        json={"name": unique_name("TestCo")}
    )
    company_id = company_response.json()["data"]["id"]

    # Test
    response = await authenticated_client.post("/api/jobs", json={...})
    assert response.status_code == 200
```

**After (Test Runner Pattern):**
```python
async def test_create_job(test_runner):
    test_runner.print_if_not_progress("\n🧪 Testing job creation")
    start = time.time()

    # Company already exists!
    response = await test_runner.authenticated_client.post(
        f"{test_runner.base_url}/api/jobs",
        json={"company_id": test_runner.base_company_id, ...}
    )

    success = response.status_code == 200
    test_runner.log_test("Job Creation", success, "Message", time.time() - start)

    if not success:
        return

    assert response.status_code == 200
```

**Benefits:**
- ✅ **30-40% less code** - No redundant setup
- ✅ **45% faster** - Pre-configured environment
- ✅ **Structured logging** - See timing and results
- ✅ **Easier debugging** - Clear visibility into execution

#### Pre-configured Environment

The test runner provides these resources ready to use:

**Base Company:**
- `test_runner.base_company_id` - UUID of base company
- `test_runner.base_company_name` - Company name (unique per test run)

**Base Jobs (4 jobs):**
- `test_runner.base_jobs[0]` - Backend Engineer
- `test_runner.base_jobs[1]` - Frontend Engineer
- `test_runner.base_jobs[2]` - Full Stack Engineer
- `test_runner.base_jobs[3]` - DevOps Engineer

**Base Contacts (3 contacts, if available):**
- `test_runner.base_contacts[0]` - Alice Johnson
- `test_runner.base_contacts[1]` - Bob Smith
- `test_runner.base_contacts[2]` - Carol Davis

#### Helper Methods

```python
# Create resources with automatic unique naming
company = await test_runner.create_test_company("Stripe", industry="FinTech")
job = await test_runner.create_test_job(company["id"], "Backend Engineer")
contact = await test_runner.create_test_contact("Jane", "Doe", company_id=company["id"])

# Retrieve base resources
company = await test_runner.get_base_company()
job = await test_runner.get_base_job(0)  # Backend Engineer
contact = await test_runner.get_base_contact(0)  # Alice Johnson

# Utility methods
await test_runner.restore_base_jobs()  # Reset jobs to active state
await test_runner.deactivate_all_jobs()  # Deactivate all base jobs
```

#### Structured Logging

```python
# Single step
start = time.time()
response = await test_runner.authenticated_client.post(...)
success = response.status_code == 200
test_runner.log_test("Step Name", success, "Message", time.time() - start)

# Multi-step workflow
async def test_workflow(test_runner):
    test_runner.print_if_not_progress("\n🧪 Testing workflow")

    # Step 1
    start = time.time()
    # ... do something ...
    test_runner.log_test("Workflow - Step 1", success, "Created resource", time.time() - start)

    # Step 2
    start = time.time()
    # ... do something ...
    test_runner.log_test("Workflow - Step 2", success, "Updated resource", time.time() - start)
```

**Output (with `--test-output` flag):**
```
🧪 Testing workflow
✓ Workflow - Step 1: Created resource (0.15s)
✓ Workflow - Step 2: Updated resource (0.23s)
```

#### Migration from Old Pattern

**Step 1:** Change fixture
```python
# Before
async def test_feature(authenticated_client):

# After
async def test_feature(test_runner):
```

**Step 2:** Use pre-configured resources
```python
# Before
company_response = await authenticated_client.post("/api/companies", ...)
company_id = company_response.json()["data"]["id"]

# After
company_id = test_runner.base_company_id  # Already exists!
```

**Step 3:** Update HTTP client calls
```python
# Before
response = await authenticated_client.post("/api/jobs", json={...})

# After
response = await test_runner.authenticated_client.post(
    f"{test_runner.base_url}/api/jobs",
    json={...}
)
```

**Step 4:** Add structured logging
```python
# Add at test start
test_runner.print_if_not_progress("\n🧪 Testing feature name")

# Add timing
start = time.time()
response = await test_runner.authenticated_client.post(...)
success = response.status_code == 200
test_runner.log_test("Test Name", success, "Message", time.time() - start)

# Add early return
if not success:
    return
```

**See `tests/e2e/README.md` for complete documentation and examples.**

---

## Test Fixtures

### Available Fixtures (from `conftest.py`)

#### 1. `clean_database`

**Purpose**: Truncates all tables for clean state (MODULE TESTS ONLY)

**Usage**:
```python
@pytest.mark.asyncio
async def test_dao_method(clean_database):
    """Test DAO with clean database"""
    # Database is empty, safe to create test data
    result = await dao.create(data)
    assert result is not None
```

**When to use**: Module tests that need to test DAOs directly

**When NOT to use**: E2E tests (they use unique_name() for isolation)

---

#### 2. `test_user`

**Purpose**: Provides persistent test user for authentication tests

**Usage**:
```python
@pytest.mark.asyncio
async def test_user_exists(test_user):
    """Test with existing test user"""
    assert test_user.username == "testuser"
    assert test_user.email == "test@example.com"
```

**Credentials**:
- Username: `testuser`
- Email: `test@example.com`
- Password: `testpass123`

---

#### 3. `auth_token`

**Purpose**: Provides authentication token for protected endpoints

**Usage**:
```python
@pytest.mark.asyncio
async def test_with_token(auth_token):
    """Test with auth token"""
    # Token is automatically obtained via HTTP login
    assert auth_token is not None
```

**Note**: Usually you'll use `authenticated_client` instead, which includes the token automatically.

---

#### 4. `http_client`

**Purpose**: Provides unauthenticated HTTP client for testing public endpoints

**Usage**:
```python
async def test_health_check(http_client):
    """Test health check endpoint"""
    response = await http_client.get("/health")
    assert response.status_code == 200
```

**Base URL**: `http://localhost:8001` (test server)

---

#### 5. `authenticated_client`

**Purpose**: Provides authenticated HTTP client with Bearer token

**Usage**:
```python
async def test_get_jobs(authenticated_client):
    """Test getting jobs (protected endpoint)"""
    response = await authenticated_client.get("/api/jobs")
    assert response.status_code == 200
```

**Headers**: Automatically includes `Authorization: Bearer <token>`

---

#### 6. `clear_db_pools` (autouse)

**Purpose**: Clears database connection pools between tests

**Usage**: Automatic - runs after every test

**Why**: Handles asyncio event loop changes between tests

---

## VCR Cassette Management

### What is VCR.py?

VCR.py **records HTTP interactions** and **replays them** in subsequent test runs. This allows E2E tests to:
- ✅ Test with real API responses
- ✅ Run tests without making actual API calls (speed + cost savings)
- ✅ Work offline
- ✅ Ensure consistent test results

### Cassette Location

```
tests/e2e/cassettes/
├── test_enrich_company_from_apollo.yaml
├── test_fetch_apollo_jobs.yaml
├── test_search_apollo_people_free.yaml
└── ...
```

### Using VCR in Tests

```python
import vcr
import os

# Configure VCR
my_vcr = vcr.VCR(
    cassette_library_dir='tests/e2e/cassettes',
    record_mode=os.getenv('VCR_RECORD_MODE', 'once'),  # Record once, replay forever
    match_on=['uri', 'method'],  # Match by URL + HTTP method
    filter_headers=['authorization', 'X-Api-Key'],  # Don't record API keys!
    decode_compressed_response=True,
)

# Use cassette decorator
@my_vcr.use_cassette('test_example.yaml')
async def test_with_external_api(authenticated_client):
    """Test that makes external API call"""
    # First run: Records HTTP interaction to cassette
    # Subsequent runs: Replays from cassette
    response = await authenticated_client.post("/api/external-call")
    assert response.status_code == 200
```

### Recording Modes

**`once`** (default):
- Record cassette on first run
- Replay from cassette on subsequent runs
- **Use for**: Stable external APIs

**`all`**:
- Always re-record cassettes
- **Use for**: Updating cassettes when API changes

**Setting mode**:
```bash
# Default: replay from cassettes
./tests/run_tests.sh --e2e

# Re-record all cassettes
./tests/run_tests.sh --e2e --rerecord
```

### Security: Filtering Headers

**CRITICAL**: Always filter sensitive headers:

```python
my_vcr = vcr.VCR(
    filter_headers=['authorization', 'X-Api-Key'],  # Don't record API keys!
)
```

This prevents API keys from being recorded in cassettes (which are committed to git).

### When to Re-record Cassettes

Re-record when:
- ✅ External API response format changes
- ✅ Adding new test parameters
- ✅ Testing error scenarios
- ✅ API returns different data

```bash
# Re-record specific test
./tests/run_tests.sh --e2e --test test_apollo_integration --rerecord

# Re-record all E2E tests
./tests/run_tests.sh --e2e --rerecord
```

---

## Test Data Patterns

### Unique Names for Test Isolation

E2E tests use `unique_name()` helper to ensure test isolation:

```python
from .test_helpers import unique_name

async def test_create_company(authenticated_client):
    """Test creating a company"""
    response = await authenticated_client.post(
        "/api/companies",
        json={"name": unique_name("Stripe")}  # e.g., "Stripe-1732144800"
    )
    assert response.status_code == 200
```

**Why?**
- Tests can run in parallel without conflicts
- Tests can run multiple times without cleanup
- Each test run creates unique data
- No need to truncate tables (like module tests)

**Implementation** (`test_helpers.py`):
```python
import time

def unique_name(base: str) -> str:
    """Generate unique name with timestamp suffix"""
    timestamp = int(time.time())
    return f"{base}-{timestamp}"
```

### Test Data Guidelines

**Module Tests**:
- ✅ Use `clean_database` fixture
- ✅ Create minimal test data
- ✅ Use simple, predictable values
- ❌ Don't use `unique_name()` (database is cleaned)

**E2E Tests**:
- ✅ Use `unique_name()` for names
- ✅ Use real websites for companies (e.g., "stripe.com")
- ✅ Create complete, realistic data
- ❌ Don't use `clean_database` fixture

---

## Debugging Failed Tests

### 1. Read the Error Message

Pytest provides detailed error messages:

```
FAILED tests/module/test_job_manager.py::test_create_job - AssertionError: assert 'Backend' == 'Frontend'
```

**Key info**:
- File: `tests/module/test_job_manager.py`
- Test function: `test_create_job`
- Error type: `AssertionError`
- Details: `assert 'Backend' == 'Frontend'`

### 2. Run Test in Verbose Mode

```bash
./tests/run_tests.sh --verbose --test test_job_manager:test_create_job
```

Shows:
- Full stack trace
- Print statements
- Detailed assertion failures

### 3. Use Debug Flags for Detailed Output

**CRITICAL: When debugging E2E test failures, ALWAYS use both flags:**

```bash
./tests/run_tests.sh --test test_name:function --info-logs --test-output
```

**Why Both Flags?**

1. **`--info-logs`**: Shows application-level execution details
   - API requests/responses
   - Database queries and timing
   - Service initialization
   - Error stack traces from application code

2. **`--test-output`**: Shows test-level output
   - Disables pytest output capture
   - Shows print statements from tests
   - Shows `test_runner.log_test()` structured output
   - Full pytest output with timing

**Example: Debugging Without Flags** (Hard to Debug)

```bash
./tests/run_tests.sh --test test_jobs_flow:test_create_job

# Output:
FAILED tests/e2e/test_jobs_flow.py::test_create_job
# That's it! No context, no logs, no timing.
```

**Example: Debugging With Flags** (Easy to Debug)

```bash
./tests/run_tests.sh --test test_jobs_flow:test_create_job --info-logs --test-output

# Output:
🧪 Testing job creation
INFO: POST /api/jobs - Request: {"company_id": "abc123", "title": "Backend Engineer"}
INFO: Database query: INSERT INTO jobs (company_id, title, ...) VALUES (...) - 15ms
INFO: Response: 200 OK - {"status": "success", "data": {"id": "job-123"}}
✓ Job Creation: Created job successfully (0.23s)
PASSED
```

You can immediately see:
- What the test was doing (creating a job)
- The exact API request sent
- The database query executed and timing
- The response received
- Whether it passed or failed
- How long each step took

**Common Debugging Scenarios:**

#### Scenario 1: Test Fails with No Error Message

```bash
# ❌ Bad: Can't see what happened
./tests/run_tests.sh --test test_name

# ✅ Good: See full execution details
./tests/run_tests.sh --test test_name --info-logs --test-output
```

The debug flags show:
- Exactly which API call failed
- The error response from the server
- The database state at failure
- Timing to identify if it's a timeout issue

#### Scenario 2: Test is Slow

```bash
# Use --test-output to see structured timing from test_runner
./tests/run_tests.sh --test test_name --test-output

# Output shows where time is spent:
✓ Setup Environment: Ready (0.05s)
✓ Create Company: Success (0.12s)
✓ Create Jobs: Success (1.23s)  # ← Slow step identified!
✓ Test Feature: Success (0.08s)
```

Now you know exactly where to optimize.

#### Scenario 3: Database or API Issues

```bash
# Use --info-logs to see actual queries and API calls
./tests/run_tests.sh --test test_name --info-logs

# Output shows queries and timing:
INFO: Query: SELECT * FROM jobs WHERE company_id = $1
INFO: Query took 850ms  # ← Slow query identified!
INFO: POST to /api/apollo/search - 401 Unauthorized  # ← API issue!
```

#### Scenario 4: Tests Work Locally but Fail in CI

```bash
# Run with both flags to capture full diagnostic output
./tests/run_tests.sh --test test_name --info-logs --test-output > debug.log 2>&1

# Share debug.log for investigation
# It will contain complete execution trace
```

#### Scenario 5: Intermittent Failures

```bash
# Run test multiple times with full logging
for i in {1..10}; do
    echo "Run $i:"
    ./tests/run_tests.sh --test test_name --info-logs --test-output
done

# Detailed logs help identify race conditions or timing issues
```

**Flag Combinations:**

| Flags | Use Case | Output |
|-------|----------|--------|
| (none) | Normal test runs | Minimal (dots + progress bar) |
| `--verbose` | See full pytest output | Detailed traceback on failures |
| `--info-logs` | Debug application logic | Application logs (DB, API calls) |
| `--test-output` | Debug test logic | Test print statements + timing |
| `--info-logs --test-output` | **Full debugging** | Everything (recommended) |

**Pro Tips:**

1. **Always start with both flags** when investigating failures
   ```bash
   ./tests/run_tests.sh --test test_name --info-logs --test-output
   ```

2. **Check logs/test_server.log** for additional server-side details
   - E2E tests run against a test server
   - Server logs show additional context
   - Especially useful for 500 errors

3. **Use test_runner.log_test()** in new tests for automatic timing output
   ```python
   start = time.time()
   response = await test_runner.authenticated_client.post(...)
   test_runner.log_test("Operation", success, "message", time.time() - start)
   ```

4. **The -s flag** (from --test-output) shows print() in real-time during test execution
   - Helps identify where test hangs
   - Shows progress through multi-step tests
   - Essential for debugging async operations

5. **Combine with --verbose** for maximum detail
   ```bash
   ./tests/run_tests.sh --test test_name --verbose --info-logs --test-output
   ```
   - `--verbose`: Long tracebacks from pytest
   - `--info-logs`: Application execution details
   - `--test-output`: Test execution details
   - Together: Complete picture of what happened

**When NOT to Use Debug Flags:**

- ✅ Normal test runs (full suite) - keep output minimal
- ✅ CI/CD runs - unless debugging CI-specific issues
- ✅ Coverage reports - debug flags add noise
- ❌ But DO use them when any test fails!

### 4. Check Logs

**For E2E test failures**, check test server logs:

```bash
# View recent logs
tail -50 logs/test_server.log

# Follow logs in real-time
tail -f logs/test_server.log
```

Look for:
- Exceptions and stack traces
- Database errors
- Validation errors
- HTTP request/response details

### 5. Use Print Debugging

```python
@pytest.mark.asyncio
async def test_example():
    result = await manager.method()
    print(f"DEBUG: result = {result}")  # Will show in verbose mode
    assert result["key"] == "expected"
```

Run with verbose mode to see print output:
```bash
./tests/run_tests.sh --verbose --test test_example
```

### 6. Run Single Test

```bash
# Run single test function
./tests/run_tests.sh --test test_job_manager:test_create_job

# Run single test file
./tests/run_tests.sh --test test_job_manager
```

### 7. Check Database State

For module tests with database:

```bash
# Connect to test database
psql -h localhost -U melting -d melting_db

# Check data
SELECT * FROM jobs;
SELECT * FROM companies;
```

### 8. Common Failure Patterns

**Mock not set up correctly**:
```python
# ❌ Wrong: Mock not called
with patch('melting.core.dao.jobs_dao'):
    result = await manager.method()  # Mock has no behavior!

# ✅ Correct: Mock has behavior
with patch('melting.core.dao.jobs_dao') as mock_dao:
    mock_dao.get_by_id = AsyncMock(return_value=expected)
    result = await manager.method()
```

**Missing await**:
```python
# ❌ Wrong: Missing await
result = manager.async_method()  # Returns coroutine, not result!

# ✅ Correct: Use await
result = await manager.async_method()
```

**VCR cassette mismatch**:
```
vcr.errors.CannotOverwriteExistingCassetteException
```

Solution: Re-record cassette:
```bash
./tests/run_tests.sh --e2e --test test_name --rerecord
```

---

## Coverage Reporting

### Generate Coverage Report

```bash
# Run tests with coverage
./tests/run_tests.sh --coverage

# Run specific tests with coverage
./tests/run_tests.sh --module --coverage
./tests/run_tests.sh --e2e --coverage
```

### View Coverage Report

**Terminal Output**:
```
Name                                    Stmts   Miss  Cover   Missing
---------------------------------------------------------------------
src/melting/core/jobs/job_manager.py      45      2    96%   23, 67
src/melting/core/dao/jobs_dao.py          78      5    94%   45-49
---------------------------------------------------------------------
TOTAL                                    1234     56    95%
```

**HTML Report**:
```bash
# Open in browser
open htmlcov/index.html

# View specific file
open htmlcov/src_melting_core_jobs_job_manager_py.html
```

### Coverage Goals

**Current Coverage**: ~95% (excellent!)

**Targets**:
- **Critical paths**: 100% (auth, payment, data integrity)
- **Business logic**: 95%+ (managers, DAOs)
- **Utilities**: 90%+ (helpers, utils)
- **Overall**: 90%+

### Improving Coverage

1. **Identify uncovered lines**:
   - Check HTML report for highlighted lines
   - Look for missing branches (if/else not fully tested)

2. **Add targeted tests**:
   - Cover error cases
   - Cover edge cases
   - Cover all branches

3. **Don't chase 100% blindly**:
   - Some code is hard to test (OS-specific, timing-dependent)
   - Focus on business logic and critical paths

---

## Best Practices

### General

✅ **DO**:
- Write descriptive test names: `test_create_job_with_invalid_company_id`
- Test one thing per test function
- Use clear arrange-act-assert structure
- Add docstrings to test functions
- Keep tests simple and readable
- Test error cases, not just happy paths

❌ **DON'T**:
- Write tests that depend on each other
- Use hardcoded IDs or timestamps
- Skip error case testing
- Test implementation details (test behavior, not internals)
- Make tests overly complex

### Module Tests

✅ **DO**:
- Mock all external dependencies (DAOs, HTTP clients)
- Test business logic in isolation
- Use `clean_database` for DAO tests
- Verify mocks were called correctly (`assert_called_once_with`)
- Test validation logic thoroughly

❌ **DON'T**:
- Make real HTTP calls
- Access real database (except DAO tests with `clean_database`)
- Use `unique_name()` (use `clean_database` instead)
- Test multiple layers together (that's what E2E tests are for)

### E2E Tests

✅ **DO**:
- Test complete workflows
- Use `unique_name()` for test isolation
- Use VCR cassettes for external APIs
- Test realistic user scenarios
- Verify database state after operations
- Use `authenticated_client` for protected endpoints

❌ **DON'T**:
- Use `clean_database` fixture (breaks concurrent tests)
- Hardcode resource IDs
- Make tests depend on each other
- Skip VCR cassettes for expensive APIs

### VCR Cassettes

✅ **DO**:
- Filter sensitive headers (`authorization`, `X-Api-Key`)
- Commit cassettes to git
- Re-record when API changes
- Use descriptive cassette names
- Document what each cassette tests

❌ **DON'T**:
- Record API keys in cassettes
- Forget to re-record when API changes
- Use same cassette for multiple unrelated tests
- Delete cassettes without re-recording

### Test Data

✅ **DO**:
- Use `unique_name()` in E2E tests
- Use realistic data (real company websites)
- Create minimal data for tests
- Clean up resources in teardown (if needed)

❌ **DON'T**:
- Use shared test data across tests
- Hardcode timestamps or IDs
- Create unnecessary test data
- Leave orphaned test data

---

## Examples

### Complete Module Test Example

```python
"""Module tests for CompanyManager"""
import pytest
from datetime import datetime
from unittest.mock import AsyncMock, patch
from melting.core.companies import company_manager
from melting.core.dao.models import Company
from melting.core.exceptions import ValidationException


@pytest.mark.asyncio
async def test_create_company():
    """Test creating a company via manager"""
    # Arrange: Mock company that will be created
    mock_company = Company(
        id="test-company-id",
        name="Test Company",
        website="https://test.com",
        created_at=datetime.now(),
        updated_at=datetime.now()
    )

    with patch('melting.core.dao.companies_dao') as mock_dao:
        # Setup mock behavior
        mock_dao.create = AsyncMock(return_value=mock_company)

        # Act: Call manager
        company = await company_manager.create_company(
            name="Test Company",
            website="https://test.com"
        )

        # Assert: Verify results
        assert company["name"] == "Test Company"
        assert company["website"] == "https://test.com"

        # Verify DAO was called correctly
        mock_dao.create.assert_called_once()
        call_args = mock_dao.create.call_args[0][0]
        assert call_args["name"] == "Test Company"


@pytest.mark.asyncio
async def test_create_company_validation():
    """Test company creation validation"""
    # Missing name
    with pytest.raises(ValidationException, match="Company name is required"):
        await company_manager.create_company(
            name="",  # Invalid!
            website="https://test.com"
        )

    # Invalid website
    with pytest.raises(ValidationException, match="Invalid website URL"):
        await company_manager.create_company(
            name="Test Company",
            website="not-a-url"  # Invalid!
        )
```

### Complete E2E Test Example (Test Runner Pattern)

```python
"""E2E tests for job workflow - DataLinx pattern"""
import time
from .test_helpers import unique_url


async def test_create_job(test_runner):
    """Test creating a new job"""
    test_runner.print_if_not_progress("\n🧪 Testing job creation")
    start = time.time()

    # Company already exists! Use test_runner.base_company_id
    response = await test_runner.authenticated_client.post(
        f"{test_runner.base_url}/api/jobs",
        json={
            "company_id": test_runner.base_company_id,
            "title": "Backend Engineer",
            "application_url": unique_url("testco.com/jobs/backend"),
            "location": "San Francisco, CA",
            "role_type": "Backend",
            "seniority_level": "Mid",
            "employment_type": "Full-time",
            "salary_min": 120000,
            "salary_max": 180000
        }
    )

    # Structured logging with timing
    success = response.status_code == 200
    test_runner.log_test(
        "Job Creation",
        success,
        "Created job successfully" if success else f"Failed: {response.status_code}",
        time.time() - start
    )

    # Early return pattern
    if not success:
        return

    # Assertions
    data = response.json()
    assert data["status"] == "success"
    assert data["data"]["title"] == "Backend Engineer"
    assert data["data"]["company_id"] == test_runner.base_company_id
    assert data["data"]["salary_min"] == 120000
    assert "id" in data["data"]
    assert data["data"]["is_active"] is True


async def test_complete_workflow(test_runner):
    """Test multi-step workflow with structured logging"""
    test_runner.print_if_not_progress("\n🧪 Testing complete workflow")

    # Step 1: Create company
    start = time.time()
    company = await test_runner.create_test_company(
        "TechStartup",
        industry="Technology"
    )
    company_id = company["id"]
    test_runner.log_test(
        "Workflow - Create Company",
        True,
        f"Created {company['name']}",
        time.time() - start
    )

    # Step 2: Bulk add jobs
    start = time.time()
    jobs_response = await test_runner.authenticated_client.post(
        f"{test_runner.base_url}/api/jobs/bulk",
        json={
            "jobs": [
                {
                    "company_id": company_id,
                    "title": "Backend Engineer",
                    "application_url": unique_url("techstartup.com/backend")
                },
                {
                    "company_id": company_id,
                    "title": "Frontend Engineer",
                    "application_url": unique_url("techstartup.com/frontend")
                }
            ]
        }
    )
    success = jobs_response.status_code == 200
    test_runner.log_test(
        "Workflow - Bulk Add Jobs",
        success,
        "Added 2 jobs" if success else f"Failed: {jobs_response.status_code}",
        time.time() - start
    )

    # Step 3: Search jobs
    start = time.time()
    search_response = await test_runner.authenticated_client.post(
        f"{test_runner.base_url}/api/jobs/search?company_id={company_id}"
    )
    count = search_response.json()["data"]["count"]
    success = count == 2
    test_runner.log_test(
        "Workflow - Search Jobs",
        success,
        f"Found {count} jobs (expected 2)",
        time.time() - start
    )
```

**Output with `--test-output` flag:**
```
🧪 Testing complete workflow
✓ Workflow - Create Company: Created TechStartup_abc123 (0.15s)
✓ Workflow - Bulk Add Jobs: Added 2 jobs (0.23s)
✓ Workflow - Search Jobs: Found 2 jobs (expected 2) (0.08s)
```

**See the following files for more examples:**
- `tests/e2e/test_runner_example.py` - Complete examples with all patterns
- `tests/e2e/test_jobs_flow.py` - Job API tests using test_runner
- `tests/e2e/test_workflow_integration.py` - Multi-step workflow tests
- `tests/e2e/README.md` - Complete test runner documentation

---

## Quick Reference

### Common Commands

```bash
# Run all tests
./tests/run_tests.sh

# Module tests only (fast)
./tests/run_tests.sh --module

# E2E tests only
./tests/run_tests.sh --e2e

# Specific test
./tests/run_tests.sh --test test_job_manager

# Coverage report
./tests/run_tests.sh --coverage

# Re-record VCR cassettes
./tests/run_tests.sh --e2e --rerecord

# Verbose output
./tests/run_tests.sh --verbose
```

### Common Patterns

```python
# Module test with mock
with patch('melting.core.dao.xyz_dao') as mock:
    mock.method = AsyncMock(return_value=result)
    await manager.method()

# E2E test with auth
async def test_example(authenticated_client):
    response = await authenticated_client.get("/api/endpoint")
    assert response.status_code == 200

# E2E test with VCR
@my_vcr.use_cassette('test.yaml')
async def test_example(authenticated_client):
    # External API calls recorded/replayed
    response = await authenticated_client.post("/api/external")

# Unique test data
json={"name": unique_name("Company")}
```

---

## Additional Resources

- [TEST_SERVER_GUIDE.md](../tests/TEST_SERVER_GUIDE.md) - Test server setup and usage
- [pytest documentation](https://docs.pytest.org/)
- [VCR.py documentation](https://vcrpy.readthedocs.io/)
- [AsyncMock documentation](https://docs.python.org/3/library/unittest.mock.html#unittest.mock.AsyncMock)
- [CLAUDE.md](../CLAUDE.md) - Architecture and coding guidelines

---

**Last Updated**: November 2025
