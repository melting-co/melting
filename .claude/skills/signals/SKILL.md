---
name: signals
description: Run and manage the local signals scraping workflow. Use for daily signal scraping, monitoring results, and manual linking of unresolved signals.
---

# Signals Workflow

STARTER_CHARACTER = 📡

This skill manages the local signals scraping workflow in `services/scraper/local/signals/`.

When starting, announce: "📡 Using signals workflow skill"

## Quick Reference

| Intent | Command |
|--------|---------|
| "run signals", "scrape signals" | `run` (always dry-run first) |
| "sync companies", "update cache" | `sync-companies` |
| "status", "show stats" | `status` |
| "unlinked", "unresolved" | `unlinked` |
| "upload resolved" | `upload-resolved` |
| Default | `status` |

## Environment Setup

**All commands must be run with venv and env vars loaded:**

```bash
cd /Users/daviscohen/projects/melting && set -a && source .env && set +a && source venv/bin/activate && cd services/scraper
```

Prefix for any command:
```bash
cd /Users/daviscohen/projects/melting && set -a && source .env && set +a && source venv/bin/activate && cd services/scraper && python -m local.signals.daily_workflow [OPTIONS]
```

## Architecture Overview

```
┌─────────────┐     ┌─────────────┐     ┌─────────────┐     ┌─────────────┐
│   SCRAPE    │────▶│   RESOLVE   │────▶│   REVIEW    │────▶│   UPLOAD    │
│   Sources   │     │ Cache+Apollo│     │   (human)   │     │  Production │
└─────────────┘     └─────────────┘     └─────────────┘     └─────────────┘
      │                   │                   │                   │
      ▼                   ▼                   ▼                   ▼
  state/seen_urls    cache/companies     storage/resolved    Backend upserts
```

### Data Flow

1. **Scrape** - Run scrapers for each source (YC, TechCrunch, A16Z, BuiltIn, etc.)
2. **Filter URLs** - Skip URLs already seen (tracked in state manager)
3. **Resolve** - Match company names to IDs:
   - Check local cache (synced from prod)
   - If not found, search Apollo API
   - Create `local:uuid` for new companies
4. **Store** - Save resolved signals to `storage/resolved/`
5. **Deduplicate** - Before upload, remove duplicates:
   - Filter signals already in `storage/uploaded/` (historical dedup)
   - Merge same-company signals from different sources (cross-source dedup)
6. **Upload** - POST to `/api/internal/signals` with full company data (enrichment fields included)
7. **Backend** - `signals_manager.bulk_upsert_companies()` upserts companies by domain with all enrichment data, then links signals

### Local IDs

Companies discovered via Apollo get temporary `local:xxx` IDs:
- Format: `local:xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx`
- Backend matches by domain and creates/links to real company records
- Local IDs never persist in production database

## Directory Structure

```
services/scraper/local/signals/
├── cache/
│   └── companies.json       # Company cache (829 companies)
│                            # - 109 synced from production
│                            # - 720 Apollo-discovered with local:xxx IDs
│
├── storage/
│   ├── pending/             # Scraped but not resolved (rarely used)
│   ├── resolved/            # Ready for upload (with company_id)
│   │   └── {date}_{source}.json
│   └── uploaded/            # Already sent to production
│       └── {date}_{source}.json
│
├── state/                   # Seen URL tracking (per-source)
├── output/                  # Legacy pipeline output (deprecated)
├── source_scrapers/         # Individual scraper implementations
└── docs/                    # Documentation
```

## Commands

### Command: run

Run the daily signal workflow. **ALWAYS use `--dry-run` first.**

#### Step 1: Dry run (scrape and resolve only)

```bash
cd /Users/daviscohen/projects/melting && set -a && source .env && set +a && source venv/bin/activate && cd services/scraper && python -m local.signals.daily_workflow --dry-run
```

#### Step 2: Report and confirm

After dry run, report to the user:
- Sources processed and any failures
- Signals scraped per source
- Signals resolved (with link rate %)
- Signals that would be uploaded

Then **ASK**: "Ready to upload X signals to production? (yes/no)"

#### Step 3: Upload after explicit approval

```bash
cd /Users/daviscohen/projects/melting && set -a && source .env && set +a && source venv/bin/activate && cd services/scraper && python -m local.signals.daily_workflow
```

**NEVER upload without user confirmation.**

### Command: sync-companies

Sync the local company cache from production. Do this before running signals if cache is stale.

```bash
cd /Users/daviscohen/projects/melting && set -a && source .env && set +a && source venv/bin/activate && cd services/scraper && python -m local.signals.daily_workflow --sync-companies
```

This calls `GET /api/internal/companies/export` (via `signals_manager.export_companies_for_cache()`) and rebuilds the local cache with full Apollo enrichment data (industry, employee count, funding info, technologies, etc.).

### Command: status

Show storage and cache statistics.

```bash
cd /Users/daviscohen/projects/melting && set -a && source .env && set +a && source venv/bin/activate && cd services/scraper && python -m local.signals.daily_workflow --status
```

Output example:
```
=== Signal Storage ===
  pending: 0 batches, 0 signals (0 linked)
  resolved: 14 batches, 989 signals (876 linked)
  uploaded: 0 batches, 0 signals (0 linked)

=== Company Cache ===
  Companies: 829
  Indexed domains: 829
  Indexed names: 829
```

### Command: unlinked

List signals that couldn't be automatically linked to companies.

```bash
cd /Users/daviscohen/projects/melting && set -a && source .env && set +a && source venv/bin/activate && cd services/scraper && python -m local.signals.daily_workflow --unlinked
```

#### Resolving Unlinked Signals

When signals can't be linked (Apollo found nothing or returned no domain):

1. Go to [apollo.io](https://app.apollo.io) and search for the company name
2. Find the correct company and note its domain
3. Add to local cache manually or let backend resolve on upload

Common reasons for unlinked:
- Ambiguous company name (e.g., "Arch" matches many companies)
- Company too new/small for Apollo's database
- Scraper didn't extract domain from source

### Command: upload-resolved

Upload previously resolved signals with company data from cache.

```bash
cd /Users/daviscohen/projects/melting && set -a && source .env && set +a && source venv/bin/activate && cd services/scraper && python -m local.signals.daily_workflow --upload-resolved
```

Add `--dry-run` to preview:
```bash
cd /Users/daviscohen/projects/melting && set -a && source .env && set +a && source venv/bin/activate && cd services/scraper && python -m local.signals.daily_workflow --upload-resolved --dry-run
```

## CLI Options

| Option | Description |
|--------|-------------|
| `--dry-run` | Preview without uploading or updating state |
| `--source NAME` | Run specific source (repeatable) |
| `--days N` | Lookback period in days (default: 7) |
| `--verbose`, `-v` | Detailed logging |
| `--no-headless` | Show browser windows (debugging) |
| `--reset-state` | Clear seen URLs before running |
| `--sync-companies` | Sync cache from production |
| `--status` | Show storage/cache stats |
| `--unlinked` | Show unlinked signals |
| `--upload-resolved` | Upload resolved signals |

## Company Cache

The cache (`cache/companies.json`) enables offline company resolution. It contains full Apollo enrichment data synced from production:

```json
{
  "version": 1,
  "count": 829,
  "companies": [
    {
      "id": "b87d9e5b-853a-47bd-82ba-e12b6c996b22",
      "name": "Example Corp",
      "domain": "example.com",
      "apollo_id": "5e577eb67defa50001b5e256",
      "industry": "software",
      "employee_count": 500,
      "city": "San Francisco",
      "state": "California",
      "country": "United States",
      "logo_url": "https://...",
      "website": "https://example.com",
      "description": "Example Corp builds...",
      "revenue": "$10M-$50M",
      "funding_stage": "Series B",
      "funding_total": 25000000,
      "phone": "+1-555-123-4567",
      "technologies": ["Python", "PostgreSQL", "React"],
      "linkedin_url": "https://linkedin.com/company/example-corp"
    }
  ]
}
```

The cache is synced from production via `--sync-companies`, which calls `signals_manager.export_companies_for_cache()`. All enrichment fields are preserved so that new signals can be uploaded with complete company data.

### Cache Indices

The cache builds in-memory indices for fast lookup:
- **domain_index**: `domain -> company_id` (primary, most reliable)
- **name_index**: `lowercase_name -> company_id` (fallback)

### Resolution Order

1. Cache lookup by domain (exact match)
2. Cache lookup by name (exact match, case-insensitive)
3. Apollo API search by company name
4. If Apollo finds domain, add to cache with `local:xxx` ID

## Deduplication

Signals are deduplicated at two levels before upload:

### 1. Historical Dedup (against uploaded)

Filters out signals that match already-uploaded signals by `(domain, signal_type, date)`.

Example:
- Day 1: TechCrunch "Stripe raises $100M" → uploaded
- Day 2: VentureFizz reports same story → **filtered out**

This prevents re-uploading the same event even if caught by different scrapers on different days.

### 2. Cross-Source Dedup (within batch)

When multiple sources report the same event in the same scrape run, keeps the best signal.

Example:
- TechCrunch reports "Acme raises $50M" (has amount, round, lead investor)
- StartupsGallery reports same story (only has amount)
- **Keep TechCrunch** (more data), remove StartupsGallery

Signals are grouped by `(company_domain, signal_type, signal_date)`. The "best" signal is chosen by:
1. Data completeness score (more fields = higher)
2. Source priority (TechCrunch > A16Z > YC > StartupsGallery > BuiltIn > etc.)

### Dedup Key

Signals are considered duplicates if they match on:
- `company_domain` (normalized, lowercase, no www)
- `signal_type` (funding or hiring)
- `signal_date` (same day)

Signals without a domain use `source_url` as fallback key.

## Sources

```python
DAILY_SOURCES = [
    # Core sources
    "yc",                    # Work at a Startup (YC companies)
    "a16z",                  # A16Z portfolio jobs
    "techcrunch",            # TechCrunch funding RSS
    "venturefizz",           # VentureFizz Boston/NE jobs
    "startups_gallery",      # Startups.gallery funding+jobs
    "welcometothejungle",    # Welcome to the Jungle (EU)
    "wellfound",             # Wellfound (disabled: Cloudflare)

    # BuiltIn regional
    "builtin_nyc", "builtin_sf", "builtin_chicago",
    "builtin_boston", "builtin_la", "builtin_austin",
    "builtin_seattle", "builtin_colorado",
]
```

## Environment Variables

| Variable | Required | Purpose |
|----------|----------|---------|
| `PRODUCTION_URL` | Yes | Backend URL (e.g., `https://melting.live`) |
| `SCRAPER_WEBHOOK_SECRET` | Yes | Auth token for internal API |
| `APOLLO_API_KEY` | Yes | Apollo API for new company resolution |
| `YC_EMAIL` | No | YC scraper auth (enables yc source) |
| `YC_PASSWORD` | No | YC scraper auth (enables yc source) |

## Troubleshooting

### "APOLLO_API_KEY not set"
New companies won't be resolved. They'll upload without company_id and backend will try to match by name.

### "YC credentials not set"
The YC source will be skipped. Other sources will run normally.

### Low link rate (<80%)
1. Run `--sync-companies` to refresh cache from production
2. Check `--unlinked` for patterns (e.g., missing scraper data)
3. Consider adding companies manually to production

### Scraper failures
Some scrapers may fail due to:
- Bot detection (Cloudflare, rate limiting)
- Site structure changes
- Network issues

Check logs with `--verbose`. Failed sources don't block others.

### Storage files growing
After successful upload, signals move from `resolved/` to `uploaded/`. Old uploaded batches can be cleaned periodically.

## Key Files

| File | Purpose |
|------|---------|
| `daily_workflow.py` | Main orchestrator |
| `local_resolver.py` | Cache + Apollo resolution |
| `local_storage.py` | Signal persistence (pending/resolved/uploaded) |
| `company_cache.py` | Local company cache |
| `deduplication.py` | Cross-source and historical deduplication |
| `upload.py` | Webhook uploader with retry |
| `state_manager.py` | Seen URL tracking |
| `apollo_client.py` | Apollo API client |
| `pipeline.py` | Legacy pipeline (deprecated) |
