# Signal Sources

How to scrape, process, and upload signals from various sources.

## Overview

Signals are events (funding, hiring) that indicate good companies to reach out to. The signal pipeline:

1. **Scrape** — Local CLI script extracts signals and saves to `pending_signals` table
2. **Resolve** — Claude skills match companies, create via Apollo if new
3. **Promote** — Resolved signals are promoted to the `signals` table

## Location

Signal scraping code lives in `scripts/signal_sources/`:

```
scripts/
├── scrape_signals.py              # CLI entry point + orchestration
└── signal_sources/
    ├── __init__.py                # Framework (SourceConfig, RawSignal, registry)
    ├── startups_gallery_jobs.py   # Hiring signals from startups.gallery/jobs
    ├── startups_gallery_news.py   # Funding signals from startups.gallery/news
    ├── techcrunch.py              # Funding signals from TechCrunch RSS
    ├── builtin.py                 # Hiring signals factory for all BuiltIn regionals
    ├── venturefizz.py             # Hiring signals from VentureFizz WP API
    └── welcometothejungle.py      # Hiring signals from WTTJ Algolia API
```

## Available Sources

| Source | Type | Method | Notes |
|--------|------|--------|-------|
| `startups_gallery_jobs` | Hiring | Playwright | JS-rendered, Load More |
| `startups_gallery_news` | Funding | Playwright | JS-rendered, Load More |
| `techcrunch` | Funding | HTTP (RSS/XML) | No browser needed |
| `builtin_nyc` | Hiring | Playwright (10 pages) | Factory pattern for all regionals |
| `builtin_sf` | Hiring | Playwright (10 pages) | |
| `builtin_boston` | Hiring | Playwright (10 pages) | |
| `builtin_chicago` | Hiring | Playwright (10 pages) | |
| `builtin_la` | Hiring | Playwright (10 pages) | |
| `builtin_austin` | Hiring | Playwright (10 pages) | |
| `builtin_seattle` | Hiring | Playwright (10 pages) | |
| `builtin_colorado` | Hiring | Playwright (10 pages) | |
| `venturefizz` | Hiring | HTTP (WP REST API) | 10 pages max |
| `welcometothejungle` | Hiring | HTTP (Algolia API) | Groups by (company, published_at) |

## Quick Start

```bash
source venv/bin/activate

# Dry run — preview signals without saving to DB
python scripts/scrape_signals.py --source techcrunch --dry-run

# Scrape and save to prod DB
python scripts/scrape_signals.py --source techcrunch

# Only signals from last 7 days
python scripts/scrape_signals.py --source techcrunch --days 7

# List available sources (any invalid name shows the list)
python scripts/scrape_signals.py --source help
```

## CLI Options

| Option | Description |
|--------|-------------|
| `--source <name>` | Source to scrape (required) |
| `--dry-run` | Extract and print, don't save to DB |
| `--days N` | Only include signals from the last N days |

## Signal Format

### Funding Signal (e.g., techcrunch)

```json
{
    "company_name": "Granola",
    "title": "Granola raises $125M...",
    "signal_date": "2026-03-25",
    "data": {
        "amount": "$125M",
        "amount_raw": 125000000,
        "round": "Series B",
        "lead_investor": "",
        "investors": [],
        "source_url": "https://techcrunch.com/2026/03/25/..."
    }
}
```

### Hiring Signal (e.g., builtin_nyc)

```json
{
    "company_name": "Datadog",
    "title": "Datadog is hiring (3 roles) on builtin_nyc",
    "signal_date": "2026-03-26",
    "data": {
        "estimated_job_count": 3,
        "jobs": [
            {"title": "Senior Engineer", "location": "New York, NY"},
            {"title": "Product Manager", "location": "Remote"}
        ],
        "company_url": "https://www.builtinnyc.com/company/datadog"
    }
}
```

## Deduplication

Signals are deduped at two levels:

1. **Pending signals:** `UNIQUE(source, source_url)` — synthetic key `{source}://{company_slug}/{date}` prevents the same source from inserting duplicates.
2. **Signals table:** `UNIQUE(LOWER(company_name), signal_type, signal_date)` — prevents cross-source duplicates at the final level.

## Adding a New Source

1. Create `scripts/signal_sources/<source>.py`:

```python
from signal_sources import RawSignal, SourceConfig

SOURCE_CONFIG = SourceConfig(
    name="my_source",
    url="https://example.com/jobs",
    category="company_hiring",  # or "company_funding"
    signal_type="hiring",       # or "funding"
    requires_browser=True,      # False for HTTP-only sources
)

async def parse(page, browser) -> list[RawSignal]:
    # page/browser are None if requires_browser=False
    # Extract and return list of RawSignal objects
    ...
```

2. Register in `scripts/signal_sources/__init__.py`:

```python
SOURCE_REGISTRY = {
    ...
    "my_source": "signal_sources.my_source",
}
```

3. Test with `--dry-run`:

```bash
python scripts/scrape_signals.py --source my_source --dry-run
```

## Architecture

```
CLI (scrape_signals.py)
  → loads source module by name from SOURCE_REGISTRY
  → if requires_browser: launches stealth Playwright browser, navigates to URL
  → if not: calls parse(None, None) — source does its own HTTP fetching
  → source module parses → list[RawSignal]
  → filters by --days if specified
  → inserts each into pending_signals via PendingSignalsDAO (or prints in --dry-run)
  → prints summary
```

## Full Pipeline (with Claude skills)

```bash
# 1. Scrape and save to pending_signals
python scripts/scrape_signals.py --source builtin_nyc --days 7

# 2. Resolve companies and promote signals (Claude skill)
/scrape-hiring-signals builtin_nyc    # for hiring sources
/scrape-news-signals techcrunch       # for funding sources
```

The skills handle Steps 2-6: retrieving pending signals, resolving companies, discovering jobs, and promoting signals.
