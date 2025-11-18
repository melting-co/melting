# Codebase Cleanup Plan

**Goal**: Clean up codebase structure before implementing Playwright scraper
**Priority**: P1 - Should be done before major new features

---

## 1. Remove Unused `src/melting/core/scraping/scrapers/` Directory

### Current State:
```
src/melting/core/scraping/scrapers/
├── __init__.py
├── base_scraper.py           # Abstract base class (unused)
└── greenhouse_scraper.py     # Old implementation (unused)
```

### Analysis:
- **Are these files used?** NO
  - We currently use API clients in `src/melting/connectors/` (greenhouse_client.py, lever_client.py, ashby_client.py)
  - These old scraper files appear to be from an earlier architecture
  - No imports found in the codebase (except self-imports)

### Action:
✅ **DELETE** `src/melting/core/scraping/scrapers/` directory entirely
  - The connector-based approach is superior (uses official APIs)
  - No need for HTML scraping when APIs are available

### Commands:
```bash
rm -rf src/melting/core/scraping/scrapers/
```

---

## 2. Remove `auto_discover_job_boards` Parameter

### Current State:
`CompanyManager.get_or_create_company()` has `auto_discover_job_boards=True` parameter that:
- Discovers Greenhouse/Lever/Ashby URLs during company creation
- Runs even when not needed
- Adds latency to company creation

### Problem:
- Job board discovery should happen **when finding jobs**, not when creating company
- Users might create companies for many reasons (not just job searching)
- Discovery is expensive (API calls to Apollo/OpenAI)

### Solution:
Move job board discovery to `scraping_manager.find_jobs()`:

**Before:**
```python
# Company creation discovers URLs immediately
company_result = await company_manager.get_or_create_company(
    company_name="Modular",
    auto_discover_job_boards=True  # ❌ Always runs, even if not needed
)
```

**After:**
```python
# Company creation is fast
company = await company_manager.get_or_create_company(
    company_name="Modular"
)

# Job board discovery happens when actually finding jobs
jobs = await scraping_manager.find_jobs(company_name="Modular")
# ↑ This method will discover job boards if not already cached
```

### Changes Required:

#### 2.1 Update `CompanyManager.get_or_create_company()`
**File**: `src/melting/core/companies/company_manager.py`

Remove:
- `auto_discover_job_boards` parameter
- Job board discovery logic
- Just create/get company with domain

#### 2.2 Update `CompanyManager.create_company()`
**File**: `src/melting/core/companies/company_manager.py`

Remove:
- `auto_discover_job_boards` parameter
- Job board discovery logic

#### 2.3 Update `scraping_manager.find_jobs()`
**File**: `src/melting/core/scraping/scraping_manager.py`

Add job board discovery:
```python
async def find_jobs(self, company_name: str) -> Dict:
    # Get or create company
    company = await company_manager.get_or_create_company(company_name)

    # Discover job boards if not already cached
    if not company["job_board_urls"]:
        from melting.core.common.job_board_discovery import discover_job_boards

        urls = await discover_job_boards(
            company_name=company["name"],
            company_website=company["website"]
        )

        # Cache discovered URLs
        await companies_dao.update_job_board_urls(
            company["id"],
            urls["urls"]
        )
```

---

## 3. Reorganize Utilities: `common/` vs `utils/`

### Current State:
```
src/melting/core/common/
├── database.py             # Database connection management
├── datetime_utils.py       # Date parsing utilities
├── domain_finder.py        # Domain discovery utility
├── job_board_discovery.py  # Job board URL discovery
├── jsonb_utils.py          # JSONB conversion utilities
├── logging.py              # Logging configuration
├── pool_manager.py         # Connection pool management
├── singleton_validator.py  # Singleton pattern validator
└── thread_pool.py          # Thread pool utilities

src/melting/core/utils/
└── (empty)
```

### Problem:
- Unclear distinction between `common/` and `utils/`
- Both directories exist but only `common/` is used
- Some files in `common/` are truly utilities (datetime_utils, jsonb_utils)
- Others are infrastructure (database, pool_manager)

### Decision Matrix:

| File | Category | Should Be In |
|------|----------|--------------|
| `database.py` | **Infrastructure** | `core/common/` ✅ |
| `logging.py` | **Infrastructure** | `core/common/` ✅ |
| `pool_manager.py` | **Infrastructure** | `core/common/` ✅ |
| `thread_pool.py` | **Infrastructure** | `core/common/` ✅ |
| `singleton_validator.py` | **Infrastructure** | `core/common/` ✅ |
| `datetime_utils.py` | **Utility** | `core/utils/` ⚠️ |
| `jsonb_utils.py` | **Utility** | `core/utils/` ⚠️ |
| `domain_finder.py` | **Business Logic Utility** | `core/common/` ✅ |
| `job_board_discovery.py` | **Business Logic Utility** | `core/common/` ✅ |

### Recommendation:

**Option A: Keep everything in `common/`, delete `utils/`** (RECOMMENDED)
- Simpler: One directory for all shared code
- Less confusion: No need to decide which directory
- Easier imports: `from melting.core.common import ...`

**Option B: Split into `common/` (infrastructure) and `utils/` (helpers)**
- Move `datetime_utils.py` → `core/utils/`
- Move `jsonb_utils.py` → `core/utils/`
- Keep everything else in `common/`

### Decision: **Option A** - Keep everything in `common/`, remove empty `utils/`

**Reasoning:**
- The current structure works fine
- "Common" accurately describes shared code
- No benefit to splitting
- Less refactoring needed

### Action:
```bash
# Remove empty utils directory
rmdir src/melting/core/utils/

# Remove empty top-level scrapers directory
rmdir src/melting/scrapers/
```

---

## 4. Top-Level `scrapers/` Directory

### Current State:
```
src/melting/scrapers/
└── (empty)
```

### Action:
✅ **DELETE** - This directory is empty and unused

```bash
rmdir src/melting/scrapers/
```

---

## Summary of Changes

### Deletions:
1. ✅ `src/melting/core/scraping/scrapers/` - Old unused scrapers
2. ✅ `src/melting/core/utils/` - Empty directory
3. ✅ `src/melting/scrapers/` - Empty directory

### Code Changes:
1. ✅ Remove `auto_discover_job_boards` from `get_or_create_company()`
2. ✅ Remove `auto_discover_job_boards` from `create_company()`
3. ✅ Add job board discovery to `scraping_manager.find_jobs()`
4. ✅ Update all callers to remove `auto_discover_job_boards=True` parameter

### Directory Structure After Cleanup:
```
src/melting/
├── api/                    # API routes and servers
├── agents/                 # LangChain agents
├── connectors/             # External API clients (Greenhouse, Lever, Ashby, Apollo, OpenAI)
├── core/
│   ├── auth/              # Authentication
│   ├── common/            # Shared utilities and infrastructure ✅
│   ├── companies/         # Company domain
│   ├── contacts/          # Contact domain
│   ├── dao/               # Data Access Objects
│   ├── jobs/              # Jobs domain
│   ├── messages/          # Messages domain
│   ├── rate_limiting/     # Rate limiting
│   ├── scraping/          # Scraping orchestration
│   ├── tracking/          # Application tracking
│   └── users/             # User management
└── jobs_scheduler/         # Background job scheduling
```

---

## Implementation Checklist

### Phase 1: Safe Deletions
- [ ] Delete `src/melting/core/scraping/scrapers/` directory
- [ ] Delete `src/melting/core/utils/` directory
- [ ] Delete `src/melting/scrapers/` directory
- [ ] Run tests to ensure nothing breaks

### Phase 2: Remove `auto_discover_job_boards`
- [ ] Read `get_or_create_company()` method
- [ ] Remove `auto_discover_job_boards` parameter and logic
- [ ] Read `create_company()` method
- [ ] Remove `auto_discover_job_boards` parameter and logic
- [ ] Search for all calls to these methods
- [ ] Remove `auto_discover_job_boards=True` from all calls
- [ ] Run tests

### Phase 3: Add Discovery to `find_jobs()`
- [ ] Add job board discovery logic to `scraping_manager.find_jobs()`
- [ ] Cache discovered URLs in company record
- [ ] Test with companies that have/don't have URLs

### Phase 4: Verification
- [ ] Run full test suite
- [ ] Test company creation (should be faster)
- [ ] Test job finding (should discover URLs on-demand)
- [ ] Check logs for any import errors

---

## Testing Strategy

### Test Cases:

**Test 1: Company Creation (Should Be Fast)**
```python
# Should NOT discover job boards
company = await company_manager.get_or_create_company("Stripe")
# ✅ Company created quickly without API calls
assert company["job_board_urls"] is None or company["job_board_urls"] == {}
```

**Test 2: Job Finding (Should Discover URLs)**
```python
# Should discover job boards on first call
jobs = await scraping_manager.find_jobs("Stripe")
# ✅ Job boards discovered and cached
company = await companies_dao.get_by_name("Stripe")
assert company.job_board_urls is not None
assert len(jobs) > 0
```

**Test 3: Subsequent Calls (Should Use Cache)**
```python
# Second call should use cached URLs (no re-discovery)
jobs = await scraping_manager.find_jobs("Stripe")
# ✅ Uses cached job board URLs (fast)
```

---

## Expected Benefits

### Performance:
- ✅ **Faster company creation** - No unnecessary API calls
- ✅ **Lazy discovery** - Only discover job boards when needed
- ✅ **Better caching** - URLs discovered once and reused

### Code Quality:
- ✅ **Simpler structure** - No unused directories/files
- ✅ **Clearer separation** - Discovery happens where it's needed
- ✅ **Better UX** - Creating a company is instant

### Cost Savings:
- ✅ **Fewer API calls** - Don't discover URLs for companies that user never searches jobs for
- ✅ **Better rate limiting** - Discovery only when actually needed

---

## Risks & Mitigation

### Risk 1: Breaking Existing Code
**Mitigation:** Search for all usages of `auto_discover_job_boards` before removing

### Risk 2: Tests Failing
**Mitigation:** Run tests after each phase, fix incrementally

### Risk 3: Missing Job Boards
**Mitigation:** `find_jobs()` will discover URLs if not cached (same behavior as before)

---

## Migration Commands

```bash
# Phase 1: Delete unused directories
rm -rf src/melting/core/scraping/scrapers/
rmdir src/melting/core/utils/
rmdir src/melting/scrapers/

# Phase 2: Search for usages
grep -r "auto_discover_job_boards" src/melting/

# Phase 3: Run tests
./tests/run_tests.sh

# Phase 4: Verify structure
tree src/melting/ -L 2
```

---

## Next Steps After Cleanup

Once cleanup is complete:
1. ✅ Codebase is cleaner and easier to navigate
2. ✅ Ready to implement Playwright scraper
3. ✅ Better foundation for future features
