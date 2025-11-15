# Test Suite Improvements

## Current State

**Module Tests:** 134 tests, 6.12s ✅
**E2E Tests:** 35 tests, 54.56s ⚠️ (too slow)

**Issues:**
- E2E tests take ~55 seconds (too slow for rapid iteration)
- Some tests have timeout failures
- External API calls make tests non-deterministic
- No parallel test execution

---

## Completed Improvements

### ✅ VCR.py for HTTP Recording (Implemented)

**Status:** Completed for company scraping tests
**Impact:** Reduced external API calls, deterministic results

**What we did:**
- Installed `vcrpy` package
- Added `@my_vcr.use_cassette()` decorators to scraping tests
- Created `tests/e2e/cassettes/` directory for recordings
- Configured VCR with `record_mode='once'` and header filtering

**Results:**
- 5 scraping tests now use cassettes
- First run: Records real HTTP calls
- Subsequent runs: Replay from cassettes (~10ms vs 1-5s per call)
- Saved ~3 seconds overall (more improvement possible)

**Next Steps:**
- [ ] Add VCR to remaining E2E tests (auth, jobs, workflow)
- [ ] Commit cassettes to repo for CI/CD

---

## Recommended Improvements

### 1. Parallel Test Execution (High Priority)

**Goal:** Run E2E tests in parallel to cut time in half

**Implementation:**
```bash
pip install pytest-xdist

# Run tests with auto-detected CPU cores
pytest tests/e2e/ -n auto

# Or specify number of workers
pytest tests/e2e/ -n 4
```

**Expected Impact:**
- 54s → 20-25s (50-60% faster)
- Requires test isolation (already achieved with unique_name pattern)

**Effort:** Low (1 hour)

**Steps:**
1. Install `pytest-xdist`
2. Update `tests/run_tests.sh` to add `--parallel` flag
3. Verify tests don't conflict (they already use unique names)
4. Update CI/CD configuration

**Risks:**
- Database connection pool limits (currently max=2, may need increase)
- Shared resources (unlikely with current design)

---

### 2. Expand VCR Coverage (Medium Priority)

**Goal:** Record/replay ALL external HTTP calls in E2E tests

**Files to Update:**
- `tests/e2e/test_auth_flow.py` (if any external calls)
- `tests/e2e/test_jobs_flow.py` (if any external calls)
- `tests/e2e/test_companies_flow.py` (remaining tests)
- `tests/e2e/test_workflow_integration.py` (if any external calls)

**Expected Impact:**
- 54s → 30-40s (25-45% faster)
- More deterministic tests
- Can run offline

**Effort:** Medium (2-3 hours)

**Steps:**
1. Identify all tests making external HTTP calls
2. Add `@my_vcr.use_cassette()` decorators
3. Run tests to record cassettes
4. Verify cassettes don't contain sensitive data
5. Commit cassettes to repo

---

### 3. Optimize Database Setup (Medium Priority)

**Goal:** Reduce database setup time per test

**Current Behavior:**
- Database is recreated for each test file
- `clean_database` fixture truncates tables between tests

**Optimization Options:**

**Option A: Transaction Rollback (Fastest)**
```python
# conftest.py
@pytest.fixture
async def db_transaction():
    """Wrap each test in a transaction that rolls back"""
    async with database.transaction():
        yield
        # Auto-rollback on test completion
```

**Benefits:**
- ~10x faster than truncation
- True isolation between tests

**Risks:**
- Some tests may need real commits (scraping workflow)

**Option B: Selective Cleanup**
```python
# Only clean tables that were modified
@pytest.fixture
async def clean_database(request):
    # Track which tables test used
    yield
    # Only truncate modified tables
```

**Expected Impact:**
- 54s → 45-50s (10-15% faster)

**Effort:** Medium (3-4 hours)

---

### 4. Test Fixtures for Common Data (Low Priority)

**Goal:** Pre-populate common test data to avoid repetitive setup

**Current Pattern:**
```python
# Every test creates its own company
async def test_something(authenticated_client):
    company = await create_company(...)  # Slow
    # Test logic
```

**Improved Pattern:**
```python
# Shared fixture for common companies
@pytest.fixture(scope="session")
async def test_companies():
    """Create common test companies once"""
    return {
        'stripe': await create_company("Stripe"),
        'anthropic': await create_company("Anthropic"),
    }

async def test_something(authenticated_client, test_companies):
    company = test_companies['stripe']  # Fast
    # Test logic
```

**Expected Impact:**
- 54s → 48-52s (5-10% faster)
- Less test code duplication

**Effort:** Low (2 hours)

**Risks:**
- Tests may unintentionally modify shared data
- Need careful isolation

---

### 5. Reduce Test Server Startup Time (Low Priority)

**Goal:** Faster test server initialization

**Current:**
```bash
Starting test server on port 8001...
Waiting for test server to be ready...
✓ Test server is running (PID: 54433)
```

**Optimization:**
- Pre-compile Python modules
- Use `uvicorn` worker with `--reload` disabled
- Reduce health check polling interval

**Expected Impact:**
- Saves 1-2 seconds on startup

**Effort:** Low (1 hour)

---

### 6. Smarter Test Selection (Medium Priority)

**Goal:** Only run affected tests based on code changes

**Implementation:**
```bash
# Use pytest-testmon to track code coverage per test
pip install pytest-testmon

# Only run tests affected by changed files
pytest --testmon

# Or use pytest-picked for git-aware selection
pip install pytest-picked
pytest --picked
```

**Expected Impact:**
- Local development: Run 10-20 tests instead of 169
- Huge time savings during development

**Effort:** Low (1 hour)

---

### 7. Performance Profiling (Low Priority)

**Goal:** Identify slowest tests and optimize

**Implementation:**
```bash
# Profile test execution
pytest --durations=10  # Show 10 slowest tests

# Or use pytest-benchmark
pip install pytest-benchmark
```

**Example Output:**
```
10 slowest tests:
25.3s test_greenhouse_scraping_workflow
12.1s test_workflow_integration
8.5s test_scraped_jobs_have_required_fields
...
```

**Benefits:**
- Identify bottlenecks
- Focus optimization efforts
- Track performance regressions

**Effort:** Low (30 minutes)

---

## Priority Matrix

| Improvement | Impact | Effort | Priority |
|-------------|--------|--------|----------|
| Parallel Execution | High (50% faster) | Low | **1. High** |
| Expand VCR Coverage | Medium (25% faster) | Medium | **2. Medium** |
| Optimize DB Setup | Medium (10% faster) | Medium | **3. Medium** |
| Test Fixtures | Low (5% faster) | Low | 4. Low |
| Smarter Selection | High (dev only) | Low | 5. Medium |
| Performance Profiling | N/A (diagnostic) | Low | 6. Low |
| Server Startup | Low (2s) | Low | 7. Low |

---

## Recommended Implementation Order

### Phase 1: Quick Wins (1-2 hours)
1. ✅ **VCR for scraping tests** (DONE)
2. **Parallel test execution** with pytest-xdist
3. **Performance profiling** to identify bottlenecks

**Expected Result:** 54s → 20-25s (50% improvement)

### Phase 2: Deep Optimization (3-4 hours)
4. **Expand VCR coverage** to all E2E tests
5. **Optimize database setup** with transactions
6. **Test fixtures** for common data

**Expected Result:** 20s → 10-15s (additional 50% improvement)

### Phase 3: Developer Experience (2-3 hours)
7. **Smarter test selection** (pytest-testmon or pytest-picked)
8. **Reduce server startup time**
9. **CI/CD optimization** (cache dependencies, parallel jobs)

**Expected Result:** Local development: Run only affected tests (~5-10s)

---

## Target Goals

**Current:**
- Module tests: 6.12s ✅ (acceptable)
- E2E tests: 54.56s ⚠️ (too slow)
- Total: ~60s

**After Phase 1:**
- Module tests: 6s ✅
- E2E tests: 20-25s ✅
- Total: ~30s

**After Phase 2:**
- Module tests: 6s ✅
- E2E tests: 10-15s ✅✅
- Total: ~20s

**After Phase 3 (local dev):**
- Only run affected tests: ~5-10s ✅✅✅

---

## Implementation Checklist

### Parallel Execution
- [ ] Install `pytest-xdist`
- [ ] Add `--parallel` flag to `run_tests.sh`
- [ ] Increase DB connection pool if needed
- [ ] Test for race conditions
- [ ] Update CI/CD configuration

### VCR Coverage
- [ ] Audit remaining E2E tests for external calls
- [ ] Add VCR decorators to identified tests
- [ ] Record cassettes
- [ ] Review cassettes for sensitive data
- [ ] Commit cassettes to repo
- [ ] Add cassette refresh instructions to README

### Database Optimization
- [ ] Implement transaction rollback fixture
- [ ] Test with scraping workflows (may need real commits)
- [ ] Measure performance improvement
- [ ] Update conftest.py

### Test Selection
- [ ] Install pytest-testmon or pytest-picked
- [ ] Configure for local development
- [ ] Document usage in README
- [ ] Add to developer onboarding guide

---

## Maintenance

**VCR Cassettes:**
- Review quarterly for API changes
- Re-record when external APIs update
- Keep cassettes in version control
- Document re-recording process

**Performance Monitoring:**
- Track test suite duration in CI/CD
- Alert if tests exceed time thresholds
- Regular profiling to catch regressions

**Test Isolation:**
- Verify parallel execution doesn't cause conflicts
- Monitor for flaky tests
- Ensure unique test data per test

---

## Conclusion

**Priority 1:** Implement parallel execution (biggest immediate impact)
**Priority 2:** Expand VCR coverage (deterministic + fast)
**Priority 3:** Optimize database setup (incremental improvement)

**Target:** Reduce E2E test time from 54s to 10-15s (70-80% improvement)

This will make the test suite fast enough for rapid development iteration while maintaining comprehensive coverage.
