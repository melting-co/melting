# Greenhouse Scraping MVP - Direct Async Approach

## Executive Summary

Build minimal viable Greenhouse job scraping with **direct async endpoints** (no Celery initially). Test with real companies to validate scraping logic, then add Celery for batch processing in Phase 2.

**Timeline:** 2-3 hours for Phase 1, test with real companies same day

---

## Current State (Already Complete ✅)

### Phase 1-3: Foundation Built
- ✅ **Database Schema v0.4.0**: `external_id`, `raw_data`, `job_board_urls` columns added
- ✅ **DAOs Updated**: `get_by_external_id()`, `update()`, `update_job_board_urls()`
- ✅ **Greenhouse Connector**: `greenhouse_client.fetch_jobs(url, page)` with 1s rate limiting
- ✅ **Scraping Manager**: Full orchestration with deduplication (new/updated/unchanged)
- ✅ **Tests Passing**: 32 E2E tests + 122 module tests
- ✅ **DataLinx Pattern**: Shared database (melting_db), data isolation via unique IDs

**Key Files:**
```
src/melting/
├── connectors/greenhouse/greenhouse_client.py   ✅ Complete
├── core/scraping/scraping_manager.py            ✅ Complete
├── core/dao/jobs_dao.py                         ✅ Updated
├── core/dao/companies_dao.py                    ✅ Updated
└── core/companies/company_manager.py            ✅ Updated (OpenAI discovery)
```

---

## Phase 1: Direct Async Scraping Endpoints (MVP)

**Goal:** Add simple async endpoints that call `scraping_manager` directly. No Celery, no background jobs - just synchronous HTTP requests that return results.

### 1.1 Add Scraping Endpoints

**File:** `src/melting/api/routes/companies.py`

**Add these endpoints:**

```python
from melting.core.scraping.scraping_manager import scraping_manager
from melting.core.exceptions import ValidationException

@router.post("/{company_id}/scrape/greenhouse")
async def scrape_company_greenhouse(
    company_id: str,
    force_rescrape: bool = False,
    current_user: dict = Depends(get_current_user)
) -> Dict[str, Any]:
    """
    Scrape Greenhouse jobs for a company (synchronous).

    This is a direct async call that blocks until scraping completes.
    Typically takes 5-30 seconds depending on job count.

    Args:
        company_id: Company ID to scrape
        force_rescrape: If True, re-scrape all jobs even if unchanged

    Returns:
        {
            "status": "success",
            "message": "Successfully scraped 45 jobs",
            "data": {
                "company_name": "CircleSo",
                "total_jobs_found": 45,
                "new_jobs": 12,
                "updated_jobs": 3,
                "unchanged_jobs": 30,
                "errors": []
            }
        }
    """
    try:
        result = await scraping_manager.scrape_company_greenhouse_jobs(
            company_id=company_id,
            force_rescrape=force_rescrape
        )

        return {
            "status": "success",
            "message": f"Successfully scraped {result['total_jobs_found']} jobs",
            "data": result
        }

    except ValidationException as e:
        return {
            "status": "failed",
            "message": str(e)
        }
```

**Why in `companies.py` not `jobs.py`?**
- Scraping is a company action ("scrape this company's jobs")
- RESTful pattern: `POST /api/companies/{id}/scrape/greenhouse`
- Keeps job endpoints focused on CRUD operations

### 1.2 Update Company Creation for Testing

**File:** `src/melting/api/routes/companies.py`

**Update existing `create_company` endpoint:**

```python
class CreateCompanyRequest(BaseModel):
    name: str
    website: Optional[str] = None
    career_page_url: Optional[str] = None
    description: Optional[str] = None
    industry: Optional[str] = None
    company_size: Optional[str] = None
    location: Optional[str] = None
    auto_discover_job_boards: bool = True  # NEW: Enable by default

@router.post("")
async def create_company(request: CreateCompanyRequest) -> Dict[str, Any]:
    """Create new company with optional job board discovery"""
    company_manager = get_company_manager()
    result = await company_manager.create_company(
        **request.model_dump()
    )

    return {
        "status": "success",
        "message": "Company created successfully",
        "data": {
            "company": result["company"],
            "discovered_urls": result.get("discovered_urls")  # Show what was found
        }
    }
```

### 1.3 Add Helper Endpoint to Set Job Board URLs

**File:** `src/melting/api/routes/companies.py`

**Add this endpoint for manual URL configuration:**

```python
class UpdateJobBoardUrlsRequest(BaseModel):
    job_board_urls: Dict[str, str]  # {"greenhouse": "https://...", "lever": "https://..."}

@router.put("/{company_id}/job-board-urls")
async def update_job_board_urls(
    company_id: str,
    request: UpdateJobBoardUrlsRequest,
    current_user: dict = Depends(get_current_user)
) -> Dict[str, Any]:
    """
    Manually set job board URLs for a company.

    Useful when OpenAI discovery fails or returns wrong URLs.

    Example:
        PUT /api/companies/{id}/job-board-urls
        {
            "job_board_urls": {
                "greenhouse": "https://job-boards.greenhouse.io/circleso",
                "lever": "https://jobs.lever.co/gensyn"
            }
        }
    """
    company_manager = get_company_manager()

    # Get company to verify it exists
    company = await company_manager.get_company(company_id)

    # Update URLs
    from melting.core.dao import companies_dao
    await companies_dao.update_job_board_urls(
        company_id=company_id,
        job_board_urls=request.job_board_urls
    )

    return {
        "status": "success",
        "message": "Job board URLs updated",
        "data": {
            "company_id": company_id,
            "job_board_urls": request.job_board_urls
        }
    }
```

---

## Phase 2: Test with Real Companies

**Goal:** Validate scraping works end-to-end with actual Greenhouse job boards.

### 2.1 Test Company List

Use these companies for testing (small job counts):

| Company | Greenhouse URL | Expected Jobs |
|---------|---------------|---------------|
| **CircleSo** | `https://job-boards.greenhouse.io/circleso` | ~20-30 jobs |
| **Gensyn** | `https://job-boards.greenhouse.io/gensyn` | ~10-15 jobs |
| **Lila Sciences** | `https://job-boards.greenhouse.io/lilasciences` | ~5-10 jobs |

### 2.2 Manual Testing Workflow

**Step 1: Start the dev server**
```bash
cd /path/to/melting
source venv/bin/activate
python src/melting/api/servers/main.py
```

**Step 2: Get auth token**
```bash
# Register or login
curl -X POST http://localhost:8000/api/auth/login \
  -H "Content-Type: application/json" \
  -d '{
    "username": "testuser",
    "password": "testpass123"
  }'

# Save token
export TOKEN="your-token-here"
```

**Step 3: Create test company (with auto-discovery)**
```bash
curl -X POST http://localhost:8000/api/companies \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "name": "CircleSo",
    "website": "https://www.circle.so",
    "auto_discover_job_boards": true
  }' | jq

# Save company_id from response
export COMPANY_ID="uuid-here"
```

**Step 4: Verify job board URL was discovered**
```bash
curl http://localhost:8000/api/companies/$COMPANY_ID \
  -H "Authorization: Bearer $TOKEN" | jq '.data.job_board_urls'

# Should see: {"greenhouse": "https://job-boards.greenhouse.io/circleso"}
```

**Step 5: If discovery failed, set URL manually**
```bash
curl -X PUT http://localhost:8000/api/companies/$COMPANY_ID/job-board-urls \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "job_board_urls": {
      "greenhouse": "https://job-boards.greenhouse.io/circleso"
    }
  }' | jq
```

**Step 6: Trigger scraping**
```bash
curl -X POST "http://localhost:8000/api/companies/$COMPANY_ID/scrape/greenhouse" \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" | jq

# Should return:
# {
#   "status": "success",
#   "message": "Successfully scraped 24 jobs",
#   "data": {
#     "company_name": "CircleSo",
#     "total_jobs_found": 24,
#     "new_jobs": 24,
#     "updated_jobs": 0,
#     "unchanged_jobs": 0,
#     "errors": []
#   }
# }
```

**Step 7: Verify jobs were created**
```bash
curl -X POST http://localhost:8000/api/jobs/search \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d "{\"company_id\": \"$COMPANY_ID\"}" | jq '.data.count'

# Should show: 24 (or whatever was scraped)
```

**Step 8: Test force rescrape (should be unchanged)**
```bash
curl -X POST "http://localhost:8000/api/companies/$COMPANY_ID/scrape/greenhouse?force_rescrape=false" \
  -H "Authorization: Bearer $TOKEN" | jq

# Should return:
# {
#   "data": {
#     "new_jobs": 0,
#     "updated_jobs": 0,
#     "unchanged_jobs": 24
#   }
# }
```

### 2.3 Validation Checklist

**For each test company, verify:**
- [ ] Company created successfully
- [ ] OpenAI discovered correct Greenhouse URL (or manual set works)
- [ ] Scraping completes without errors
- [ ] All jobs inserted into database
- [ ] Jobs have `external_id`, `scraper_source='greenhouse'`
- [ ] Second scrape shows jobs as "unchanged"
- [ ] Jobs visible via search endpoint
- [ ] Check `logs/server.log` for errors

### 2.4 Expected Issues & Fixes

**Issue: OpenAI discovers wrong URL**
- Fix: Use manual endpoint to set correct URL
- Future: Improve OpenAI prompt with examples

**Issue: Greenhouse changed HTML structure**
- Symptom: `SystemOperationException: Could not extract job data`
- Fix: Update regex in `greenhouse_client.py`
- Check: Visit URL in browser, inspect `window.__remixContext`

**Issue: Rate limiting**
- Symptom: HTTP 429 from Greenhouse
- Current: 1 second delay should prevent this
- If it happens: Increase delay to 2 seconds

**Issue: Jobs not deduplicating**
- Check: `SELECT external_id, scraper_source, COUNT(*) FROM jobs GROUP BY external_id, scraper_source HAVING COUNT(*) > 1;`
- Should return 0 rows (unique constraint enforces this)

---

## Phase 3: Add Automated Tests

**Goal:** Add integration tests with real Greenhouse URLs for CI/CD.

### 3.1 Integration Test with Real Company

**File:** `tests/integration/test_greenhouse_scraping.py`

```python
"""
Integration tests for Greenhouse scraping with real URLs.

These tests hit actual Greenhouse job boards, so they:
- Run slowly (rate limited to 1 req/sec)
- May break if companies change their job boards
- Should be marked as @pytest.mark.integration for optional running
"""
import pytest
from melting.core.dao import companies_dao, jobs_dao
from melting.core.scraping.scraping_manager import scraping_manager


@pytest.mark.integration
@pytest.mark.asyncio
async def test_scrape_circleso_greenhouse(clean_database):
    """Test scraping CircleSo (small company, ~20-30 jobs)"""

    # Create test company with known Greenhouse URL
    company = await companies_dao.create({
        'name': 'CircleSo (Integration Test)',
        'website': 'https://circle.so',
        'job_board_urls': {
            'greenhouse': 'https://job-boards.greenhouse.io/circleso'
        }
    })

    # Scrape jobs
    result = await scraping_manager.scrape_company_greenhouse_jobs(
        company_id=company.id
    )

    # Verify results
    assert result['company_name'] == 'CircleSo (Integration Test)'
    assert result['total_jobs_found'] > 0, "CircleSo should have some jobs"
    assert result['new_jobs'] == result['total_jobs_found'], "First scrape should be all new"
    assert result['updated_jobs'] == 0
    assert result['unchanged_jobs'] == 0
    assert len(result['errors']) == 0, f"Should have no errors, got: {result['errors']}"

    # Verify jobs in database
    jobs = await jobs_dao.search(company_id=company.id)
    assert len(jobs) == result['total_jobs_found']

    # Verify job structure
    first_job = jobs[0]
    assert first_job.external_id is not None
    assert first_job.scraper_source == 'greenhouse'
    assert first_job.raw_data is not None
    assert first_job.title is not None
    assert first_job.application_url is not None

    # Test rescrape (should be unchanged)
    rescrape_result = await scraping_manager.scrape_company_greenhouse_jobs(
        company_id=company.id,
        force_rescrape=False
    )

    assert rescrape_result['new_jobs'] == 0
    assert rescrape_result['updated_jobs'] == 0
    assert rescrape_result['unchanged_jobs'] == result['total_jobs_found']


@pytest.mark.integration
@pytest.mark.asyncio
async def test_scrape_multiple_pages(clean_database):
    """Test scraping company with multiple pages of jobs"""

    # Use a larger company if CircleSo is too small
    company = await companies_dao.create({
        'name': 'Stripe (Integration Test)',
        'job_board_urls': {
            'greenhouse': 'https://job-boards.greenhouse.io/stripe'
        }
    })

    result = await scraping_manager.scrape_company_greenhouse_jobs(
        company_id=company.id
    )

    # Stripe should have 50+ jobs (multiple pages)
    assert result['total_jobs_found'] > 50, "Stripe should have many jobs"
    assert len(result['errors']) == 0
```

### 3.2 Run Integration Tests

```bash
# Run only integration tests
pytest tests/integration/ -v -m integration

# Skip integration tests in CI (too slow)
pytest tests/ -v -m "not integration"
```

---

## Phase 4: Celery Background Jobs (Future)

**Goal:** Add background job processing for batch scraping.

**When to do this:**
- After validating Phases 1-3 work perfectly
- When you have 10+ companies to scrape
- When you need periodic scraping (daily at 2 AM)

**What to build:**
1. `src/melting/workers/celery_app.py` - Celery configuration (PostgreSQL broker)
2. `src/melting/workers/scraping_tasks.py` - Background tasks
3. Add endpoints:
   - `POST /api/companies/{id}/scrape/greenhouse?async=true` - Queue job
   - `GET /api/scraping/status/{task_id}` - Check status
4. Run Celery worker: `celery -A melting.workers.celery_app worker`

**Benefits of waiting:**
- Validate scraping logic first (simpler to debug)
- Don't need Celery until you have scale
- Can test with real companies immediately

---

## Phase 5: Expand to Ashby and Lever (Future)

**Goal:** Support multiple job board platforms.

**Order:**
1. **Ashby** - Similar to Greenhouse (JSON embedded in HTML)
2. **Lever** - Different structure, may need different parsing

**Pattern to follow:**
```
src/melting/connectors/
├── greenhouse/
│   ├── __init__.py
│   └── greenhouse_client.py    ✅ Done
├── ashby/
│   ├── __init__.py
│   └── ashby_client.py         ❌ TODO
└── lever/
    ├── __init__.py
    └── lever_client.py          ❌ TODO
```

**Scraping manager updates:**
```python
# Add methods:
await scraping_manager.scrape_company_ashby_jobs(company_id)
await scraping_manager.scrape_company_lever_jobs(company_id)

# Or generic:
await scraping_manager.scrape_company_jobs(company_id, platform='greenhouse')
```

---

## Success Criteria

### Phase 1 Complete When:
- [ ] Endpoints added to `companies.py`
- [ ] Can trigger scraping via HTTP
- [ ] Can set job board URLs manually
- [ ] Returns scraping results synchronously

### Phase 2 Complete When:
- [ ] Successfully scraped 3+ real companies
- [ ] All jobs visible in database
- [ ] Deduplication works (rescrape = unchanged)
- [ ] No errors in logs

### Phase 3 Complete When:
- [ ] Integration tests pass with real URLs
- [ ] Can run in CI with `-m "not integration"` flag

### MVP Complete When:
- [ ] All above phases done
- [ ] Documented how to add new companies
- [ ] Ready to expand to Ashby/Lever

---

## File Checklist

**Files to modify:**
- [ ] `src/melting/api/routes/companies.py` - Add 2 endpoints
- [ ] `tests/integration/test_greenhouse_scraping.py` - New file

**Files to create:**
- [ ] `tests/integration/__init__.py` - New directory

**No other code changes needed!** All scraping logic already built.

---

## Common Issues & Debugging

### Issue: "Company does not have a Greenhouse URL"
**Fix:** Check `job_board_urls` column:
```sql
SELECT id, name, job_board_urls FROM companies WHERE id = 'uuid';
```

### Issue: "Could not extract job data from Greenhouse page"
**Debug:** Check HTML structure:
```python
import httpx
async with httpx.AsyncClient() as client:
    response = await client.get("https://job-boards.greenhouse.io/circleso")
    print(response.text)
    # Look for: window.__remixContext = {...}
```

### Issue: Scraping hangs
**Cause:** Too many jobs, synchronous endpoint times out
**Fix:** Add timeout or move to Celery (Phase 4)

### Issue: Duplicate jobs created
**Check:** Unique constraint:
```sql
SELECT indexname, indexdef
FROM pg_indexes
WHERE tablename = 'jobs'
  AND indexname = 'idx_jobs_external_id_scraper_source';
```

---

## Timeline Estimate

| Phase | Time | Blocker Risk |
|-------|------|--------------|
| Phase 1: Add Endpoints | 1 hour | Low |
| Phase 2: Test Real Companies | 1-2 hours | Medium (OpenAI discovery may fail) |
| Phase 3: Integration Tests | 1 hour | Low |
| **Total MVP** | **3-4 hours** | - |

**Blocker mitigation:** Manual URL setting endpoint handles OpenAI failures.

---

## Next Steps

1. **Implement Phase 1** (add endpoints)
2. **Manual test with CircleSo** (validate end-to-end)
3. **Fix any issues found**
4. **Test with 2 more companies** (Gensyn, Lila Sciences)
5. **Add integration tests**
6. **Document success** → Move to Phase 4 (Celery) when needed

---

## Questions to Answer During Testing

- [ ] How long does scraping 30 jobs take? (Should be ~35 seconds with 1s delays)
- [ ] Does OpenAI correctly discover Greenhouse URLs? (Success rate?)
- [ ] Do we need force_rescrape flag, or is change detection enough?
- [ ] Should we store department info separately or keep in raw_data?
- [ ] What error handling is missing?

**Document answers in:** `plans/greenhouse_scraping_results.md`

---

## Summary

**Why this plan is better:**
- ✅ Test scraping logic immediately (no Celery complexity)
- ✅ Validate with real companies same day
- ✅ Simple to debug (fewer moving parts)
- ✅ Can add Celery later when needed
- ✅ Follows DataLinx patterns (direct async calls first)

**What we're building:**
1. Direct async scraping endpoint
2. Manual URL configuration endpoint
3. Real company testing workflow
4. Integration test suite

**What we're NOT building yet:**
- ❌ Celery workers (Phase 4, when needed)
- ❌ Ashby/Lever support (Phase 5, after validation)
- ❌ Rate limiting middleware (not needed yet)

**Ready to execute!** 🚀
