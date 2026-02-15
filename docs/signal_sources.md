# Signal Sources

How to scrape, process, and upload signals from various sources.

## Overview

Signals are events (funding, hiring, news) that indicate good companies to reach out to. The signal pipeline:

1. **Scrape** - Collect signals from various sources
2. **Upload** - Send to production via webhook
3. **Process** - Match to companies, store in database

## Location

All signal scraping code is in `services/scraper/local/signals/`:

```
services/scraper/local/signals/
├── pipeline.py              # CLI orchestration
├── upload.py                # Webhook uploader
├── docs/                    # Design documentation
├── output/                  # Scraped signals output
└── source_scrapers/         # Individual scrapers
    ├── builtin_scraper.py
    ├── startups_gallery_scraper.py
    ├── techcrunch_scraper.py
    ├── venturefizz_scraper.py
    └── yc_scraper.py
```

## Available Sources

| Source | Types | Method | Notes |
|--------|-------|--------|-------|
| BuiltIn | Funding, Hiring | Playwright | Regional sites (NYC, SF, etc.) |
| Startups Gallery | Funding, Hiring | Playwright | Links to original articles |
| TechCrunch | Funding | RSS + httpx | Fast, no browser needed |
| VentureFizz | Hiring | Playwright | Boston/Northeast focus |
| Y Combinator | Hiring | Playwright | State tracking for deduplication |

## Quick Start

```bash
cd services/scraper

# Full pipeline: scrape all → upload → process
python -m local.signals.pipeline --process

# Just scrape and save locally (no upload)
python -m local.signals.pipeline --scrape-only

# Scrape specific source only
python -m local.signals.pipeline --source techcrunch --scrape-only

# Preview what would be uploaded
python -m local.signals.pipeline --dry-run

# List available sources
python -m local.signals.pipeline --list-sources
```

## Pipeline Options

| Option | Description |
|--------|-------------|
| `--scrape-only` | Only scrape, save to output/ |
| `--upload-only` | Upload previously scraped signals |
| `--process-only` | Trigger processing of uploaded signals |
| `--process` | Full pipeline with processing at end |
| `--source X` | Scrape specific source (can repeat) |
| `--days N` | Look back N days (default: 7) |
| `--dry-run` | Preview without uploading |
| `--no-headless` | Run browsers visibly |

## Environment Variables

```bash
PRODUCTION_URL=https://melting.live
SCRAPER_WEBHOOK_SECRET=your_secret_here
```

## Individual Scrapers

### BuiltIn

Scrapes BuiltIn sites (builtinnyc.com, builtinsf.com, etc.) for funding and hiring signals.

```bash
# Funding signals
python -m local.signals.source_scrapers.builtin_scraper --type funding

# Hiring signals (fast - no profile visits)
python -m local.signals.source_scrapers.builtin_scraper --type hiring

# Both
python -m local.signals.source_scrapers.builtin_scraper --type all

# Specific region
python -m local.signals.source_scrapers.builtin_scraper --region sf --pages 3
```

**Regions:** nyc, sf, chicago, boston, la, austin, seattle, colorado

### Startups Gallery

Scrapes startups.gallery for funding and hiring signals.

```bash
# Both funding and hiring (default)
python -m local.signals.source_scrapers.startups_gallery_scraper

# Funding only
python -m local.signals.source_scrapers.startups_gallery_scraper --type funding

# Hiring only
python -m local.signals.source_scrapers.startups_gallery_scraper --type hiring
```

**Key feature:** Extracts original article URLs (Reuters, TechCrunch, etc.) for funding signals.

### TechCrunch

Scrapes TechCrunch Fundraising via RSS feed.

```bash
# Default: last 7 days
python -m local.signals.source_scrapers.techcrunch_scraper

# Custom lookback
python -m local.signals.source_scrapers.techcrunch_scraper --days 14
```

**Note:** No browser needed - uses RSS + httpx.

### VentureFizz

Scrapes VentureFizz Jobs for Boston/Northeast hiring signals.

```bash
# Default: 3 pages
python -m local.signals.source_scrapers.venturefizz_scraper

# More pages
python -m local.signals.source_scrapers.venturefizz_scraper --pages 5

# Filter to companies with 2+ jobs
python -m local.signals.source_scrapers.venturefizz_scraper --min-jobs 2
```

### Y Combinator

Scrapes Work at a Startup for YC-backed company hiring signals.

```bash
# New jobs only (uses state tracking)
python -m local.signals.source_scrapers.yc_scraper

# All jobs (no deduplication)
python -m local.signals.source_scrapers.yc_scraper --no-track-state

# Reset state and start fresh
python -m local.signals.source_scrapers.yc_scraper --reset-state
```

**Key feature:** State tracking - only emits signals for NEW jobs not seen before.

## Signal Format

### Funding Signal

```json
{
    "company_name": "Rain",
    "company_domain": "rain.xyz",
    "category": "company_funding",
    "signal_type": "funding",
    "source": "builtin_nyc",
    "source_url": "https://www.builtinnyc.com/articles/rain-raises-250m...",
    "title": "Rain Secures $250M to Build Stablecoin Payments Infrastructure",
    "signal_date": "2026-01-12",
    "data": {
        "amount": "250M",
        "round": "Series C",
        "lead_investor": "ICONIQ"
    }
}
```

### Hiring Signal

```json
{
    "company_name": "Mastercard",
    "company_domain": "",
    "category": "company_hiring",
    "signal_type": "hiring",
    "source": "builtin_nyc",
    "source_url": "https://www.builtinnyc.com/company/mastercard",
    "title": "Mastercard is hiring: 3 new positions",
    "signal_date": "2026-01-17",
    "data": {
        "new_jobs_count": 3,
        "job_titles": ["Manager, Finance", "Principal Engineer", "VP Finance"]
    }
}
```

**Note:** Hiring signals often have empty `company_domain` - users can link via "Find company" in UI.

## Adding a New Source

1. Create `source_scrapers/{source}_scraper.py`:

```python
from .models import Signal, ArticleInfo
from .utils import extract_domain_from_url

class MySourceSignalScraper:
    async def scrape(self, days: int = 7, signal_type: str = "all") -> list[dict]:
        signals = []
        # ... scraping logic ...
        return signals

if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    # Add arguments
    args = parser.parse_args()

    import asyncio
    scraper = MySourceSignalScraper()
    signals = asyncio.run(scraper.scrape())
    print(json.dumps(signals, indent=2))
```

2. Export from `source_scrapers/__init__.py`:

```python
from .my_source_scraper import MySourceSignalScraper
```

3. Register in `pipeline.py`:

```python
SOURCES = {
    # ...existing sources...
    "my_source": MySourceSignalScraper,
}
```

## Upload to Production

### Programmatic

```python
from local.signals.upload import SignalUploader

uploader = SignalUploader(
    production_url="https://melting.live",
    webhook_secret="your-secret"
)

# Upload signals
result = await uploader.upload(signals)
print(f"Uploaded {result['uploaded_count']} signals")
```

### Via Pipeline

```bash
# Upload previously scraped signals
python -m local.signals.pipeline --upload-only

# Upload and trigger processing
python -m local.signals.pipeline --upload-only --process
```

## Scheduling

For daily runs, use cron:

```bash
crontab -e

# Run daily at 7 AM
0 7 * * * cd /path/to/melting/services/scraper && \
  /path/to/venv/bin/python -m local.signals.pipeline --process \
  >> /tmp/signals_pipeline.log 2>&1
```

## Requirements

- Python 3.10+
- Playwright (`pip install playwright && playwright install chromium`)
- httpx (`pip install httpx`)

## Debugging

Run with visible browser:

```bash
python -m local.signals.source_scrapers.builtin_scraper --no-headless
```

Check output files:

```bash
ls -la services/scraper/local/signals/output/
```
