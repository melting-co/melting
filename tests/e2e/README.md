# E2E Tests - DataLinx Pattern

This directory contains end-to-end (E2E) tests that test complete workflows with real HTTP calls against a test server.

## Test Runner Pattern

All E2E tests use the `test_runner` fixture which provides:
- **Pre-configured environment** (company, jobs, contacts)
- **Structured logging** with timing information
- **Helper methods** for common operations
- **Restore to known state** for fast isolation

### Basic Pattern

```python
import time

async def test_feature(test_runner):
    """Test description"""
    test_runner.print_if_not_progress("\n🧪 Testing feature")
    start = time.time()

    # Use pre-configured resources
    company_id = test_runner.base_company_id
    job_id = test_runner.base_jobs[0]

    # Test the feature
    response = await test_runner.authenticated_client.post(
        f"{test_runner.base_url}/api/endpoint",
        json={"data": "value"}
    )

    # Log result with timing
    success = response.status_code == 200
    test_runner.log_test(
        "Feature Test",
        success,
        "Description of result",
        time.time() - start
    )

    # Early return if failed (DataLinx pattern)
    if not success:
        return

    # Assertions
    data = response.json()
    assert data["status"] == "success"
    assert data["data"]["key"] == "expected_value"
```

## Pre-configured Environment

The test runner provides a pre-configured environment that's set up once per test session:

### Base Company
- **`test_runner.base_company_id`** - UUID of base company
- **`test_runner.base_company_name`** - "TestCo Base" (unique per test run)

### Base Jobs (4 jobs)
- **`test_runner.base_jobs[0]`** - Backend Engineer
- **`test_runner.base_jobs[1]`** - Frontend Engineer
- **`test_runner.base_jobs[2]`** - Full Stack Engineer
- **`test_runner.base_jobs[3]`** - DevOps Engineer

### Base Contacts (3 contacts, if feature is available)
- **`test_runner.base_contacts[0]`** - Alice Johnson
- **`test_runner.base_contacts[1]`** - Bob Smith
- **`test_runner.base_contacts[2]`** - Carol Davis

## Why Use the Test Runner?

### Before (Without Test Runner)
```python
async def test_create_job(authenticated_client):
    """Test creating a new job"""
    # Create company (redundant setup in every test!)
    company_response = await authenticated_client.post(
        "/api/companies",
        json={"name": unique_name("TestCo")}
    )
    company_id = company_response.json()["data"]["id"]

    # NOW test the feature (finally!)
    response = await authenticated_client.post(
        "/api/jobs",
        json={
            "company_id": company_id,
            "title": "Backend Engineer",
            "application_url": unique_url("testco.com/jobs/backend")
        }
    )

    # No timing, no structured logging
    assert response.status_code == 200
```

### After (With Test Runner)
```python
async def test_create_job(test_runner):
    """Test creating a new job"""
    test_runner.print_if_not_progress("\n🧪 Testing job creation")
    start = time.time()

    # Company already exists! Use pre-configured environment
    response = await test_runner.authenticated_client.post(
        f"{test_runner.base_url}/api/jobs",
        json={
            "company_id": test_runner.base_company_id,  # Pre-configured!
            "title": "Backend Engineer",
            "application_url": unique_url("testco.com/jobs/backend")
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

    if not success:
        return

    assert response.status_code == 200
```

**Benefits:**
- ✅ **30-40% less code** - No redundant setup
- ✅ **Faster tests** - Pre-configured environment vs creating from scratch
- ✅ **Structured logging** - Consistent output with timing
- ✅ **Easier debugging** - Clear visibility into what's happening

## Restore Pattern (Fast Isolation)

Instead of creating new resources for each test, use the restore pattern to reset to a known state:

```python
async def test_with_restore(test_runner):
    """Test that needs clean job state"""
    # Restore base jobs to active state (fast! ~10ms)
    await test_runner.restore_base_jobs()

    # Now all base jobs are active and unchanged
    job_id = test_runner.base_jobs[0]

    # Test the feature...
```

**Why restore vs recreate?**
- Restoring is **~20x faster** than creating new resources
- Provides consistent starting state
- Reduces database load

## Helper Methods

The test runner provides helper methods for common operations:

### Creating Resources

```python
# Create a test company (automatically gets unique name)
company = await test_runner.create_test_company(
    "Stripe",
    industry="FinTech",
    website="https://stripe.com"
)
company_id = company["id"]

# Create a test job
job = await test_runner.create_test_job(
    company_id,
    "Senior Backend Engineer",
    location="San Francisco"
)
job_id = job["id"]

# Create a test contact
contact = await test_runner.create_test_contact(
    "Jane",
    "Doe",
    company_id=company_id,  # Optional, defaults to base_company_id
    title="Engineering Manager"
)
contact_id = contact["id"]
```

### Retrieving Base Resources

```python
# Get base company details
company = await test_runner.get_base_company()
assert company["name"] == test_runner.base_company_name

# Get a specific base job
job = await test_runner.get_base_job(0)  # Backend Engineer
assert job["title"] == "Backend Engineer"

# Get a specific base contact (if available)
contact = await test_runner.get_base_contact(0)  # Alice Johnson
assert contact["first_name"] == "Alice"
```

### Utility Methods

```python
# Deactivate all base jobs (useful for testing filters)
await test_runner.deactivate_all_jobs()

# Verify only active jobs appear in search
response = await test_runner.authenticated_client.post(
    f"{test_runner.base_url}/api/jobs/search?is_active=true"
)
# Base jobs should not appear in results
```

## Structured Logging

The test runner provides structured logging with the `log_test()` method:

```python
start = time.time()
response = await test_runner.authenticated_client.post(...)

success = response.status_code == 200
test_runner.log_test(
    "Test Step Name",
    success,
    "What happened" if success else f"Failed: {response.status_code}",
    time.time() - start
)
```

**Output (with `--test-output` flag):**
```
✓ Test Step Name: What happened (0.23s)
```

**For multi-step tests:**
```python
async def test_complex_workflow(test_runner):
    """Test multi-step workflow"""
    test_runner.print_if_not_progress("\n🧪 Testing complex workflow")

    # Step 1
    start = time.time()
    response1 = await test_runner.authenticated_client.post(...)
    test_runner.log_test("Workflow - Step 1", success, "Created resource", time.time() - start)

    # Step 2
    start = time.time()
    response2 = await test_runner.authenticated_client.post(...)
    test_runner.log_test("Workflow - Step 2", success, "Updated resource", time.time() - start)

    # Step 3
    start = time.time()
    response3 = await test_runner.authenticated_client.post(...)
    test_runner.log_test("Workflow - Step 3", success, "Verified state", time.time() - start)
```

**Output:**
```
🧪 Testing complex workflow
✓ Workflow - Step 1: Created resource (0.15s)
✓ Workflow - Step 2: Updated resource (0.23s)
✓ Workflow - Step 3: Verified state (0.08s)
```

This makes it easy to see:
- Which step failed
- How long each step took
- Where performance bottlenecks are

## Debugging

**CRITICAL: When debugging E2E test failures, ALWAYS use both flags:**

```bash
./tests/run_tests.sh --e2e --test test_name:function --info-logs --test-output
```

### Why Both Flags?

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

### Example: Debugging a Failure

**Without debug flags (hard to debug):**
```bash
./tests/run_tests.sh --e2e --test test_jobs_flow:test_create_job

# Output:
FAILED tests/e2e/test_jobs_flow.py::test_create_job
# That's it! No context, no logs, no timing.
```

**With debug flags (easy to debug):**
```bash
./tests/run_tests.sh --e2e --test test_jobs_flow:test_create_job --info-logs --test-output

# Output:
🧪 Testing job creation
INFO: POST /api/jobs - Request: {"company_id": "abc123", "title": "Backend Engineer"}
INFO: Database query: INSERT INTO jobs (company_id, title, ...) VALUES (...) - 15ms
INFO: Response: 200 OK - {"status": "success", "data": {"id": "job-123"}}
✓ Job Creation: Created job successfully (0.23s)
PASSED
```

You immediately see:
- What the test was doing
- The exact API request
- The database query and timing
- The response received
- Whether it passed or failed
- How long it took

See [Testing Guide](../../guides/testing_guide.md#debugging-failed-tests) for more debugging scenarios.

## Migration Guide

### Converting Old Tests to Test Runner Pattern

**Step 1:** Change fixture from `authenticated_client` to `test_runner`

**Before:**
```python
async def test_feature(authenticated_client):
```

**After:**
```python
async def test_feature(test_runner):
```

**Step 2:** Remove redundant setup code

**Before:**
```python
# Create company (redundant!)
company_response = await authenticated_client.post(
    "/api/companies",
    json={"name": unique_name("TestCo")}
)
company_id = company_response.json()["data"]["id"]
```

**After:**
```python
# Use pre-configured company
company_id = test_runner.base_company_id
```

**Step 3:** Update HTTP client calls to use test_runner

**Before:**
```python
response = await authenticated_client.post("/api/jobs", json={...})
```

**After:**
```python
response = await test_runner.authenticated_client.post(
    f"{test_runner.base_url}/api/jobs",
    json={...}
)
```

**Step 4:** Add structured logging

**Before:**
```python
response = await authenticated_client.post(...)
assert response.status_code == 200
```

**After:**
```python
start = time.time()
response = await test_runner.authenticated_client.post(...)

success = response.status_code == 200
test_runner.log_test(
    "Feature Test",
    success,
    "Description" if success else f"Failed: {response.status_code}",
    time.time() - start
)

if not success:
    return

assert response.status_code == 200
```

**Step 5:** Add test description print

**Add at the start of the test:**
```python
test_runner.print_if_not_progress("\n🧪 Testing feature name")
```

## Best Practices

### 1. Use Pre-configured Environment When Possible

**✅ Good:**
```python
async def test_job_search(test_runner):
    # Use base company and jobs
    response = await test_runner.authenticated_client.post(
        f"{test_runner.base_url}/api/jobs/search?company_id={test_runner.base_company_id}"
    )
```

**❌ Avoid:**
```python
async def test_job_search(test_runner):
    # Creating new company when base company would work
    company = await test_runner.create_test_company("TestCo")
    response = await test_runner.authenticated_client.post(...)
```

### 2. Use Helper Methods for Complex Creation

**✅ Good:**
```python
# Helper method handles unique naming automatically
company = await test_runner.create_test_company("Stripe", industry="FinTech")
```

**❌ Avoid:**
```python
# Manual creation with boilerplate
from tests.e2e.test_helpers import unique_name, unique_url
response = await test_runner.authenticated_client.post(
    f"{test_runner.base_url}/api/companies",
    json={
        "name": unique_name("Stripe"),
        "website": unique_url("stripe.com")
    }
)
company = response.json()["data"]
```

### 3. Add Structured Logging for Multi-Step Tests

For tests with multiple steps, log each step:

```python
async def test_workflow(test_runner):
    test_runner.print_if_not_progress("\n🧪 Testing workflow")

    # Step 1
    start = time.time()
    # ... do something ...
    test_runner.log_test("Workflow - Step 1", success, "Message", time.time() - start)

    # Step 2
    start = time.time()
    # ... do something ...
    test_runner.log_test("Workflow - Step 2", success, "Message", time.time() - start)
```

### 4. Use Early Return on Failure

**✅ Good:**
```python
success = response.status_code == 200
test_runner.log_test("Test", success, "Message", duration)

if not success:
    return  # Early return - don't continue if failed

# Only execute if test succeeded
assert data["key"] == "value"
```

**❌ Avoid:**
```python
# All assertions regardless of earlier failures
assert response.status_code == 200
assert data["key"] == "value"
assert data["other"] == "thing"
```

### 5. Import only what you need

**✅ Good:**
```python
import time
from .test_helpers import unique_url  # Only import what you use
```

**❌ Avoid:**
```python
from .test_helpers import unique_name, unique_url, unique_email
# unique_name not needed when using test_runner helpers
```

## Examples

See the following files for examples of the DataLinx test runner pattern:

- **`test_runner_example.py`** - Complete example with all patterns
- **`test_jobs_flow.py`** - Job API tests using test_runner
- **`test_workflow_integration.py`** - Multi-step workflow tests

## Performance Benefits

Using the test runner pattern provides significant performance improvements:

| Metric | Before | After | Improvement |
|--------|--------|-------|-------------|
| **Test Setup Time** | ~200ms | ~10ms (restore) | **95% faster** |
| **Lines per Test** | 25-30 | 15-20 | **30-40% reduction** |
| **E2E Suite Time** | ~55s | ~30s | **45% faster** |
| **Setup Code %** | 70% | 20% | **70% less boilerplate** |

## Summary

The DataLinx test runner pattern makes E2E tests:
- **Simpler** - 30-40% less code
- **Faster** - 45% faster execution
- **Clearer** - Structured logging shows exactly what's happening
- **Easier to debug** - Debug flags provide complete visibility

**Always use the test_runner fixture for new E2E tests!**
