# Daily Signal Workflow — Tasks

> **Version:** 1.0
> **Date:** 2026-02-24
> **Status:** Draft

## Task 1: State Manager Implementation

**Files to create:** `services/scraper/local/signals/state_manager.py`
**Files to modify:** None

**Implementation:**
- Create `SourceState` dataclass with `source`, `last_run_at`, `seen_urls` dict
- Create `StateManager` class with methods:
  - `load_state(source)` - Load from JSON file, return empty state if missing
  - `save_state(source, state)` - Write JSON file atomically
  - `get_new_signals(source, signals)` - Filter signals not in seen_urls
  - `mark_seen(source, signals)` - Add URLs to seen_urls with today's date
  - `reset_state(source=None)` - Delete state file(s)
  - `prune_old_entries(state, max_age_days=90)` - Remove old entries
- State directory: `services/scraper/local/signals/state/`
- Add `state/` to `.gitignore`

**Tests:** `services/scraper/local/signals/tests/test_state_manager.py`
- Test load/save roundtrip
- Test get_new_signals filtering
- Test mark_seen updates state
- Test prune removes old entries
- Test reset clears state

**Acceptance criteria:**
- [ ] StateManager loads/saves JSON state files
- [ ] get_new_signals correctly filters by seen_urls
- [ ] mark_seen adds URLs with dates
- [ ] prune_old_entries removes entries older than threshold
- [ ] All tests pass

**Dependencies:** None

---

## Task 2: Backend Company Resolution Endpoint

**Files to modify:**
- `src/melting/api/routes/internal.py`
- `src/melting/core/companies_manager.py`

**Implementation:**

1. Add to `companies_manager.py`:
```python
async def resolve_company(self, domain: str | None, name: str) -> ResolveResult:
    # Try by domain first
    # Try by name second
    # Create via Apollo if domain provided
    # Raise CompanyResolutionError if can't resolve
```

2. Add to `internal.py`:
```python
@router.post("/companies/resolve")
@handle_exceptions
async def resolve_company(request: CompanyResolveRequest, ...):
    return await companies_manager.resolve_company(request.domain, request.name)
```

3. Add request/response models to appropriate location

**Tests:** `tests/api/test_internal_routes.py`
- Test resolve existing company by domain
- Test resolve existing company by name
- Test create new company via Apollo
- Test error when no domain and company not found

**Acceptance criteria:**
- [ ] Endpoint returns existing company when found by domain
- [ ] Endpoint returns existing company when found by name
- [ ] Endpoint creates company via Apollo when not found
- [ ] Endpoint returns error when can't create (no domain)
- [ ] All tests pass

**Dependencies:** None

---

## Task 3: Company Resolver Client

**Files to create:** `services/scraper/local/signals/company_resolver.py`
**Files to modify:** None

**Implementation:**
- Create `ResolveResult` dataclass with `company_id`, `created`, `company_data`
- Create `CompanyResolver` class:
  - `__init__(api_base_url, api_token)` - Configure HTTP client
  - `resolve(domain, name)` - Call backend endpoint, return result
  - `resolve_batch(signals)` - Resolve all signals, attach company_id
  - In-memory cache to avoid redundant calls
  - 100ms delay between API calls (rate limiting)
- Handle errors gracefully (log warning, return None for company_id)

**Tests:** `services/scraper/local/signals/tests/test_company_resolver.py`
- Test resolve calls API correctly
- Test resolve_batch attaches company_id to signals
- Test caching avoids duplicate calls
- Test error handling (API failure doesn't crash)

**Acceptance criteria:**
- [ ] CompanyResolver calls backend endpoint
- [ ] resolve_batch attaches company_id to signals
- [ ] Cache prevents duplicate API calls for same domain
- [ ] Failures logged but don't stop processing
- [ ] All tests pass

**Dependencies:** Task 2 (backend endpoint must exist for integration)

---

## Task 4: Modify Signal Upload to Accept company_id

**Files to modify:**
- `src/melting/api/routes/internal.py` (webhook handler)
- `src/melting/core/signals_manager.py`
- `src/melting/core/dao/signals_dao.py`

**Implementation:**
- Add optional `company_id` field to signal schema in webhook
- Modify `receive_signals()` to accept and store `company_id`
- If signal has `company_id`, mark as already processed (skip processing step)
- Update `bulk_insert_signals()` to include `company_id` and `processed_at`

**Tests:** `tests/core/test_signals_manager.py`
- Test signal with company_id is inserted with that ID
- Test signal with company_id is marked as processed
- Test signal without company_id still works (backward compatible)

**Acceptance criteria:**
- [ ] Signals with company_id are inserted pre-linked
- [ ] Signals with company_id skip processing step
- [ ] Backward compatible with signals without company_id
- [ ] All tests pass

**Dependencies:** None

---

## Task 5: Daily Workflow Orchestrator

**Files to create:** `services/scraper/local/signals/daily_workflow.py`
**Files to modify:** None

**Implementation:**
- Define `DAILY_SOURCES` list (13 sources)
- Create `WorkflowResult` and `SourceResult` dataclasses
- Create `DailyWorkflow` class:
  - `__init__(state_manager, company_resolver, uploader, dry_run, verbose)`
  - `run(sources=None)` - Run workflow for sources
  - `run_source(source)` - Single source with error handling
- Flow per source:
  1. Get scraper from pipeline registry
  2. Call `scraper.scrape(days=7)`
  3. Filter new signals via state_manager
  4. Resolve companies via company_resolver
  5. Upload via uploader
  6. Update state via state_manager
- Aggregate results across sources

**Tests:** `services/scraper/local/signals/tests/test_daily_workflow.py`
- Test workflow runs all daily sources
- Test workflow filters to new signals only
- Test workflow resolves companies
- Test workflow updates state after upload
- Test dry_run doesn't upload or update state
- Test source failure doesn't stop other sources

**Acceptance criteria:**
- [ ] Workflow scrapes all daily sources
- [ ] Only new signals (not in state) are processed
- [ ] Companies are resolved before upload
- [ ] State is updated after successful upload
- [ ] Source failures don't stop workflow
- [ ] All tests pass

**Dependencies:** Tasks 1, 3, 4

---

## Task 6: CLI Interface

**Files to modify:** `services/scraper/local/signals/daily_workflow.py`

**Implementation:**
- Add `argparse` CLI with options:
  - `--dry-run`: Preview mode
  - `--source NAME`: Run specific source(s), repeatable
  - `--reset-state`: Clear state before run
  - `--verbose / -v`: Detailed logging
  - `--no-headless`: Show browser windows
  - `--days N`: Lookback period (default 7)
- Add `if __name__ == "__main__"` block
- Configure logging based on verbose flag
- Return appropriate exit codes (0, 1, 2, 3)
- Handle KeyboardInterrupt gracefully

**Tests:** Manual testing via CLI

**Acceptance criteria:**
- [ ] `python -m local.signals.daily_workflow` runs workflow
- [ ] `--dry-run` shows preview without changes
- [ ] `--source` runs specific source only
- [ ] `--reset-state` clears state before run
- [ ] Exit codes reflect success/failure
- [ ] Ctrl+C stops cleanly

**Dependencies:** Task 5

---

## Task 7: Integration Testing and Documentation

**Files to create:**
- `services/scraper/local/signals/README.md` (or update existing)

**Files to modify:** None

**Implementation:**
- Run end-to-end test with 1-2 sources
- Verify signals appear in database with company_id
- Document:
  - How to run daily workflow manually
  - Environment variables required
  - Cron configuration example
  - Troubleshooting common issues

**Acceptance criteria:**
- [ ] End-to-end test passes with real sources
- [ ] Signals arrive with company_id attached
- [ ] README documents setup and usage
- [ ] Cron example included

**Dependencies:** Tasks 1-6

---

## Task Order Summary

```
Task 1: State Manager ─────────────────────┐
                                           │
Task 2: Backend Endpoint ──────────────────┤
                                           ├──▶ Task 5: Orchestrator ──▶ Task 6: CLI ──▶ Task 7: Docs
Task 3: Company Resolver (needs Task 2) ───┤
                                           │
Task 4: Signal Upload Modification ────────┘
```

**Parallel work possible:**
- Tasks 1, 2, 4 can be done in parallel
- Task 3 depends on Task 2
- Task 5 depends on Tasks 1, 3, 4
- Tasks 6, 7 are sequential after Task 5
