# Signals Architecture

End-to-end flow from scraping to signals appearing in the UI.

## System Diagram

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                           LOCAL MACHINE                                     │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│  1. SCRAPING (per source)                                                   │
│     ┌──────────┐   ┌──────────┐   ┌──────────┐                              │
│     │TechCrunch│   │   YC     │   │BuiltIn  │  ... 15+ sources              │
│     └────┬─────┘   └────┬─────┘   └────┬─────┘                              │
│          │              │              │                                    │
│          └──────────────┼──────────────┘                                    │
│                         ▼                                                   │
│  2. STATE FILTERING                                                         │
│     StateManager.get_new_signals() → filters URLs already seen              │
│                         │                                                   │
│                         ▼                                                   │
│  3. COMPANY RESOLUTION (local_resolver.py)                                  │
│     ┌─────────────────────────────────────────────┐                         │
│     │  For each signal with company_name:         │                         │
│     │  ① cache.lookup_by_domain(domain)           │ ← cache/companies.json  │
│     │  ② cache.lookup_by_name(name)               │                         │
│     │  ③ apollo.search_company(name) + save       │ ← Apollo API (fallback) │
│     │  → Attach company_id if resolved            │                         │
│     └─────────────────────────────────────────────┘                         │
│                         │                                                   │
│                         ▼                                                   │
│  4. DEDUPLICATION (deduplication.py)                                        │
│     ┌─────────────────────────────────────────────┐                         │
│     │  filter_already_uploaded() → skip signals   │                         │
│     │    matching (domain, signal_type, date)     │                         │
│     │                                             │                         │
│     │  deduplicate_signals() → cross-source       │                         │
│     │    Keep TechCrunch > A16Z > YC > BuiltIn    │ ← SOURCE_PRIORITY       │
│     └─────────────────────────────────────────────┘                         │
│                         │                                                   │
│                         ▼                                                   │
│  5. UPLOAD (upload.py)                                                      │
│     POST /api/internal/signals {signals, companies}                         │
└─────────────────────────────────────────────────────────────────────────────┘
                          │
                          │ HTTPS (webhook_secret auth)
                          ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│                           BACKEND                                           │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│  6. COMPANY UPSERT                                                          │
│     signals_manager.bulk_upsert_companies()                                 │
│     → companies_dao.upsert_by_domain() for each company                     │
│     → Returns domain→id map for signal linking                              │
│                                                                             │
│  7. SIGNAL STORAGE                                                          │
│     signals_manager.receive_signals()                                       │
│     → signals_dao.bulk_insert_signals() with company_id pre-linked          │
│     → Deduplicates by (domain, signal_type, date) in DB                     │
│                                                                             │
│  8. PROCESSING (for unlinked signals)                                       │
│     signals_manager.process_signals()                                       │
│     → Try companies_dao.get_by_domain() then get_by_name()                  │
│     → Mark processed (linked or unlinked)                                   │
│                                                                             │
└─────────────────────────────────────────────────────────────────────────────┘
                          │
                          ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│                           UI                                                │
│  - Signals dashboard shows linked signals with company data                 │
│  - Unlinked signals show "Find company" button for manual linking           │
│  - Hot companies ranked by signal activity                                  │
└─────────────────────────────────────────────────────────────────────────────┘
```

## Key Files

| File | Purpose |
|------|---------|
| `daily_workflow.py` | Main orchestrator, runs all sources |
| `local_resolver.py` | Company resolution (cache + Apollo) |
| `deduplication.py` | Cross-source + historical dedup |
| `upload.py` | Webhook uploader with retry logic |
| `company_cache.py` | Local company cache management |
| `state_manager.py` | Tracks seen URLs per source |
| `signals_manager.py` | Backend signal/company handling |

## Company Resolution

The resolver only calls Apollo for **new companies not in cache**:

```
1. Session cache hit? → Return immediately (avoid duplicate lookups)
2. Domain in local cache? → Return cached company with full Apollo data
3. Name in local cache? → Return cached company
4. Apollo search → Generate local UUID, save to cache, return enriched result
```

### Resolution Flow (local_resolver.py)

```python
# 1. Session cache (in-memory, this run)
if cache_key in self._session_cache:
    return self._session_cache[cache_key]

# 2. Local cache by domain (most reliable)
if domain:
    company = self.cache.lookup_by_domain(domain)
    if company:
        return result  # ← No Apollo call

# 3. Local cache by name (fallback)
if name:
    company = self.cache.lookup_by_name(name)
    if company:
        return result  # ← No Apollo call

# 4. Only if NOT in cache → Apollo fallback
apollo_result = await self.apollo.search_company(name)
```

Apollo calls consume API credits, so the cache is critical. Run `--sync-companies` regularly to pull new companies from production.

## Deduplication

### Cross-Source Dedup

Groups signals by `(domain, signal_type, date)`. When multiple sources report the same event, keeps the best one.

**Source Priority** (higher = preferred):

| Source | Priority |
|--------|----------|
| techcrunch | 100 |
| a16z | 90 |
| yc | 85 |
| startups_gallery | 80 |
| welcometothejungle | 75 |
| venturefizz | 70 |
| builtin_* | 60 |
| wellfound | 50 |

### Data Scoring

If priorities are equal, keeps the signal with more useful data:

| Field | Points |
|-------|--------|
| `company_domain` present | +10 |
| `amount` in funding data | +10 |
| `company_id` present | +5 |
| `round` in data | +5 |
| `job_count` in data | +5 |
| `lead_investor` in data | +3 |
| `title` present | +2 |

### Historical Dedup

Builds a set of `(domain, signal_type, date)` keys from previously uploaded batches, filters new signals against it.

## Backend Processing

For signals that arrive without `company_id`:

1. `get_by_domain(company_domain)` — most reliable match
2. `get_by_name(company_name)` — fallback match
3. Mark as processed with link (or `None` if unlinked)

Unlinked signals remain visible in UI with "Find company" for manual linking.

## Cache Management

### Sync from Production

```bash
python -m local.signals.daily_workflow --sync-companies
```

Pulls all companies with Apollo enrichment from production → saves to `cache/companies.json`.

### Cache Contents

Each company entry includes:
- `id`, `name`, `domain`
- `apollo_id`
- `industry`, `employee_count`
- `city`, `state`, `country`
- `logo_url`, `website`, `description`
- `revenue`, `funding_stage`, `funding_total`
- `technologies`, `linkedin_url`

## Environment Variables

```bash
PRODUCTION_URL=https://melting.live
SCRAPER_WEBHOOK_SECRET=your_secret_here
APOLLO_API_KEY=your_apollo_key  # For new company resolution
YC_EMAIL=your_email             # Optional, enables YC scraper
YC_PASSWORD=your_password       # Optional, enables YC scraper
```
