# Daily Signal Workflow — Design

> **Version:** 1.0
> **Date:** 2026-02-24
> **Status:** Draft

## Technical Approach

Build a new orchestration layer on top of existing scrapers that:
1. Manages per-source state files to track seen URLs
2. Calls a new backend endpoint to resolve companies before upload
3. Attaches `company_id` to signals before uploading to existing webhook
4. Provides CLI interface for manual runs and cron automation

The design reuses all existing infrastructure (scrapers, webhook, Apollo integration) and adds only the coordination logic needed for daily automation.

## Architecture Decisions

| Decision | Options Considered | Choice | Rationale |
|----------|-------------------|--------|-----------|
| State storage | SQLite, JSON files, Redis | JSON files | Simple, no dependencies, easy to inspect/reset |
| State location | `~/.melting/`, `output/`, `state/` | `services/scraper/local/signals/state/` | Colocated with scraper code, gitignored |
| Company resolution | Backend endpoint vs. direct Apollo calls | Backend endpoint | Reuses existing Apollo integration, deduplication logic |
| Signal upload | New endpoint vs. existing webhook | Existing webhook + `company_id` field | Minimal backend changes |
| Orchestration | Modify `pipeline.py` vs. new file | New `daily_workflow.py` | Clean separation, different concerns |

## Component Design

### 1. State Manager (`services/scraper/local/signals/state_manager.py`)

```python
class StateManager:
    """Manages per-source state files for tracking seen signals."""

    def __init__(self, state_dir: Path = None):
        self.state_dir = state_dir or Path(__file__).parent / "state"
        self.state_dir.mkdir(exist_ok=True)

    def load_state(self, source: str) -> SourceState:
        """Load state for a source, returns empty state if none exists."""

    def save_state(self, source: str, state: SourceState) -> None:
        """Persist state to disk."""

    def get_new_signals(self, source: str, signals: list[dict]) -> list[dict]:
        """Filter signals to only those not in seen_urls."""

    def mark_seen(self, source: str, signals: list[dict]) -> None:
        """Add signal URLs to seen_urls, prune old entries."""

    def reset_state(self, source: str = None) -> None:
        """Clear state for one or all sources."""

    def prune_old_entries(self, state: SourceState, max_age_days: int = 90) -> SourceState:
        """Remove entries older than max_age_days."""
```

**State file format** (`state/{source}.json`):
```json
{
  "source": "techcrunch",
  "last_run_at": "2026-02-24T08:00:00Z",
  "seen_urls": {
    "https://techcrunch.com/article-1": "2026-02-20",
    "https://techcrunch.com/article-2": "2026-02-21"
  }
}
```

Key design choices:
- URLs stored as dict with date values for age-based pruning
- 90-day retention prevents unbounded growth (~10K URLs/source max)
- State saved after successful upload only (crash-safe)

### 2. Company Resolver (`services/scraper/local/signals/company_resolver.py`)

```python
class CompanyResolver:
    """Resolves company names/domains to company_ids via backend API."""

    def __init__(self, api_base_url: str, api_token: str):
        self.api_base_url = api_base_url
        self.api_token = api_token
        self._cache: dict[str, str] = {}  # domain -> company_id

    async def resolve(self, domain: str, name: str) -> ResolveResult:
        """
        Resolve company to ID, creating via Apollo if needed.
        Returns: ResolveResult(company_id, created, company_data)
        """

    async def resolve_batch(self, signals: list[dict]) -> list[dict]:
        """
        Resolve companies for all signals, attach company_id.
        Signals with empty domain use name-only resolution.
        Failures logged but don't stop processing.
        """

    def _cache_key(self, domain: str, name: str) -> str:
        """Generate cache key from domain or normalized name."""
```

Key design choices:
- In-memory cache per run to avoid redundant API calls
- Domain takes precedence over name for resolution
- Failures logged, signal uploaded without company_id (backend can still link)

### 3. Backend Endpoint (`src/melting/api/routes/internal.py`)

```python
@router.post("/companies/resolve")
@handle_exceptions
async def resolve_company(
    request: CompanyResolveRequest,
    _: str = Depends(verify_internal_token)
) -> dict:
    """
    Resolve company by domain/name, creating if necessary.

    Request: {"domain": "stripe.com", "name": "Stripe"}
    Response: {"company_id": "uuid", "created": false, "company": {...}}
    """
```

**Resolution logic** (in `companies_manager.py`):
```python
async def resolve_company(domain: str, name: str) -> ResolveResult:
    # 1. Try by domain (if provided)
    if domain:
        company = await companies_dao.get_by_domain(domain)
        if company:
            return ResolveResult(company.id, created=False, company=company)

    # 2. Try by name
    company = await companies_dao.get_by_name(name)
    if company:
        return ResolveResult(company.id, created=False, company=company)

    # 3. Create via Apollo (domain required for Apollo)
    if domain:
        company = await self.create(domain)  # Existing method
        return ResolveResult(company.id, created=True, company=company)

    # 4. Can't create without domain
    raise CompanyResolutionError(f"Cannot create company '{name}' without domain")
```

### 4. Daily Workflow Orchestrator (`services/scraper/local/signals/daily_workflow.py`)

```python
class DailyWorkflow:
    """Orchestrates daily signal scraping with state tracking and company resolution."""

    DAILY_SOURCES = [
        "startups_gallery",
        "techcrunch",
        "builtin_nyc", "builtin_sf", "builtin_chicago", "builtin_boston",
        "builtin_la", "builtin_austin", "builtin_seattle", "builtin_colorado",
        "a16z",
        "yc",
        "welcometothejungle",
    ]

    def __init__(
        self,
        state_manager: StateManager,
        company_resolver: CompanyResolver,
        uploader: SignalUploader,
        dry_run: bool = False,
        verbose: bool = False,
    ):
        self.state_manager = state_manager
        self.company_resolver = company_resolver
        self.uploader = uploader
        self.dry_run = dry_run
        self.verbose = verbose

    async def run(self, sources: list[str] = None) -> WorkflowResult:
        """
        Execute daily workflow for specified sources (or all daily sources).

        Flow:
        1. For each source:
           a. Scrape signals
           b. Filter to new signals (not in state)
           c. Resolve companies (attach company_id)
           d. Upload to webhook
           e. Update state
        2. Return aggregate results
        """

    async def run_source(self, source: str) -> SourceResult:
        """Run workflow for single source with error handling."""
```

**CLI interface**:
```python
def main():
    parser = argparse.ArgumentParser(description="Daily signal workflow")
    parser.add_argument("--dry-run", action="store_true", help="Preview without changes")
    parser.add_argument("--source", action="append", help="Run specific source(s)")
    parser.add_argument("--reset-state", action="store_true", help="Clear state before run")
    parser.add_argument("--verbose", "-v", action="store_true", help="Detailed logging")
    parser.add_argument("--no-headless", action="store_true", help="Show browsers")
    parser.add_argument("--days", type=int, default=7, help="Lookback period")

    # Parse and run
    asyncio.run(workflow.run())
```

## Data Flow

```
┌─────────────────────────────────────────────────────────────────────────┐
│                         Daily Workflow                                   │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                          │
│  For each source in DAILY_SOURCES:                                       │
│                                                                          │
│  ┌──────────┐    ┌─────────────┐    ┌────────────────┐                  │
│  │ Scraper  │───▶│ StateManager │───▶│ CompanyResolver│                  │
│  │ .scrape()│    │ .get_new()   │    │ .resolve_batch()│                  │
│  └──────────┘    └─────────────┘    └────────────────┘                  │
│       │                │                    │                            │
│       │ all signals    │ new signals        │ signals + company_id       │
│       ▼                ▼                    ▼                            │
│  ┌─────────────────────────────────────────────────────────────┐        │
│  │                    SignalUploader                            │        │
│  │            POST /api/internal/signals                        │        │
│  └─────────────────────────────────────────────────────────────┘        │
│                              │                                           │
│                              │ success                                   │
│                              ▼                                           │
│                    ┌─────────────┐                                       │
│                    │ StateManager │                                       │
│                    │ .mark_seen() │                                       │
│                    └─────────────┘                                       │
│                                                                          │
└─────────────────────────────────────────────────────────────────────────┘
```

## API Design

### POST /api/internal/companies/resolve

**Request**:
```json
{
  "domain": "stripe.com",
  "name": "Stripe"
}
```

**Response (existing company)**:
```json
{
  "company_id": "550e8400-e29b-41d4-a716-446655440000",
  "created": false,
  "company": {
    "id": "550e8400-e29b-41d4-a716-446655440000",
    "name": "Stripe",
    "domain": "stripe.com",
    "logo_url": "https://...",
    "employee_count": 8000
  }
}
```

**Response (new company created)**:
```json
{
  "company_id": "660e8400-e29b-41d4-a716-446655440001",
  "created": true,
  "company": {
    "id": "660e8400-e29b-41d4-a716-446655440001",
    "name": "NewStartup",
    "domain": "newstartup.com",
    "logo_url": null,
    "employee_count": null
  }
}
```

**Error (no domain, can't create)**:
```json
{
  "error": "Cannot create company 'Unknown Corp' without domain",
  "code": "COMPANY_RESOLUTION_FAILED"
}
```

### Modified Signal Upload

Existing webhook accepts optional `company_id` per signal:
```json
{
  "source": "techcrunch",
  "signals": [
    {
      "company_name": "Stripe",
      "company_domain": "stripe.com",
      "company_id": "550e8400-e29b-41d4-a716-446655440000",  // NEW FIELD
      "category": "company_funding",
      "signal_type": "funding",
      "source_url": "https://...",
      "title": "Stripe raises $600M",
      "signal_date": "2026-02-24",
      "data": {}
    }
  ]
}
```

Backend inserts signal with pre-filled `company_id`, skipping processing step.

## Error Handling

| Scenario | Handling |
|----------|----------|
| Scraper fails (network, timeout) | Log error, continue with next source |
| Company resolution fails | Log warning, upload signal without company_id |
| Apollo API error | Log error, upload signal without company_id |
| Webhook upload fails | Log error, do NOT update state (retry next run) |
| State file corrupted | Log error, reset to empty state, continue |
| Auth missing (YC) | Skip source with warning |

**Exit codes**:
- `0`: All sources succeeded
- `1`: Some sources failed, some succeeded
- `2`: All sources failed
- `3`: Configuration error (missing env vars)

## Security Considerations

- **Internal endpoint auth**: Uses existing `verify_internal_token` (SCRAPER_WEBHOOK_SECRET)
- **Apollo rate limits**: CompanyResolver adds 100ms delay between calls
- **No user data exposed**: Signals contain only public company info
- **State files**: Local only, contain URLs (public), gitignored

## File Structure

```
services/scraper/local/signals/
├── daily_workflow.py      # NEW: Main orchestrator + CLI
├── state_manager.py       # NEW: State tracking
├── company_resolver.py    # NEW: Company resolution client
├── state/                 # NEW: State files (gitignored)
│   ├── techcrunch.json
│   ├── builtin_nyc.json
│   └── ...
├── pipeline.py            # EXISTING: Ad-hoc pipeline
├── upload.py              # EXISTING: Webhook client
└── source_scrapers/       # EXISTING: Scraper implementations
```

## Cron Configuration

```bash
# Run at 8am and 6pm daily
0 8,18 * * * cd /path/to/melting && /path/to/venv/bin/python -m local.signals.daily_workflow >> logs/daily_signals.log 2>&1
```

**Environment requirements**:
```bash
export BACKEND_URL="http://localhost:8000"  # or production URL
export SCRAPER_WEBHOOK_SECRET="..."
export YC_EMAIL="..."      # Optional, for YC scraper
export YC_PASSWORD="..."   # Optional, for YC scraper
```
