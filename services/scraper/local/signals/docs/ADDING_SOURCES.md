# Adding New Signal Sources

This guide explains how to add new scrapers to find hiring and funding signals.

## Overview

We scrape websites that aggregate startup/tech company news to find:
- **Funding signals**: Companies that raised money (Series A, seed, etc.)
- **Hiring signals**: Companies actively hiring (job boards, career pages)

These signals help users discover companies worth pursuing for job applications.

## Current Sources

| Source | Type | URL | Notes |
|--------|------|-----|-------|
| A16Z | Hiring | jobs.a16z.com | A16Z portfolio jobs |
| BuiltIn | Both | builtin.com | Regional tech job boards (NYC, SF, Chicago, Boston, LA, Austin, Seattle, Colorado) |
| Startups.gallery | Both | startups.gallery | Aggregates funding news and jobs |
| TechCrunch | Funding | techcrunch.com/category/fundraising | RSS feed |
| VentureFizz | Hiring | venturefizz.com | Boston/Northeast focus |
| Welcome to the Jungle | Hiring | welcometothejungle.com | EU companies (Algolia API) |
| Wellfound | Hiring | wellfound.com | Disabled - Cloudflare protection |
| Y Combinator | Hiring | workatastartup.com | YC company jobs (auth required) |

## Finding New Sources

Good sources to look for:
- Regional tech job boards (like BuiltIn but for other cities)
- Startup news aggregators
- VC portfolio pages with job listings
- Industry-specific job boards (fintech, healthcare, etc.)
- Funding announcement aggregators

## Using Claude to Add a Source

Use the `/add-signal-source` skill which guides through:

1. **Exploring** the source with Playwright browser tools
2. **Evaluating** if the data is worth scraping
3. **Implementing** a scraper following existing patterns
4. **Registering** it in the pipeline
5. **Testing** the scraper

Example conversation:
```
You: I want to add a scraper for [website]. /add-signal-source

Claude: [Uses Playwright to explore the site, evaluates the data,
        writes the scraper code, and helps you test it]
```

## Manual Process

If not using the skill:

### Step 1: Explore the Source

Open the website and look for:
- Where the data is (jobs page, news feed, etc.)
- How data is structured (cards, tables, lists)
- Pagination pattern (URL params? infinite scroll?)
- Date information (can we filter by recency?)
- Company identification (names, domains, profile links)

### Step 2: Evaluate

Ask yourself:
- Is this data unique vs our existing scrapers?
- Is the site reliable and scrapable?
- How many signals per week could we get?
- Is there a specific focus (region, industry)?

### Step 3: Implement

Create a new file: `source_scrapers/[name]_scraper.py`

Follow the pattern in `venturefizz_scraper.py`:
- Class with `__init__` (headless, request_delay, source)
- `async def scrape()` main method returning `list[dict]`
- Helper methods for extraction
- Use `Signal` model from `models.py`

### Step 4: Register

1. Add export to `source_scrapers/__init__.py`
2. Add entry to `SCRAPERS` dict in `pipeline.py`
3. Add to `DAILY_SOURCES` list in `daily_workflow.py`

### Step 5: Test

```bash
cd /Users/daviscohen/projects/melting
set -a && source .env && set +a
source venv/bin/activate
cd services/scraper

# Run standalone with visible browser
python -m local.signals.source_scrapers.[name]_scraper --no-headless

# Run via daily workflow (dry-run)
python -m local.signals.daily_workflow --source [name] --dry-run --no-headless
```

## File Structure

```
services/scraper/local/signals/
├── daily_workflow.py        # Main CLI orchestrator
├── pipeline.py              # Legacy CLI (still works)
├── upload.py                # Webhook upload logic
├── local_resolver.py        # Company resolution (cache + Apollo)
├── local_storage.py         # Signal batch storage
├── company_cache.py         # Local company cache
├── deduplication.py         # Cross-source deduplication
├── state_manager.py         # Seen URL tracking
├── apollo_client.py         # Apollo API client
├── cache/                   # Company cache (gitignored)
├── storage/                 # Signal batches (gitignored)
│   ├── pending/
│   ├── resolved/
│   └── uploaded/
├── state/                   # State files (gitignored)
├── docs/                    # Documentation (you are here)
└── source_scrapers/
    ├── __init__.py          # Exports all scrapers
    ├── models.py            # Signal dataclass
    ├── utils.py             # Shared utilities (domain extraction, dates)
    ├── a16z_scraper.py
    ├── builtin_scraper.py
    ├── startups_gallery_scraper.py
    ├── techcrunch_scraper.py
    ├── venturefizz_scraper.py
    ├── welcome_to_the_jungle_scraper.py
    ├── wellfound_scraper.py
    └── yc_scraper.py
```

## Signal Format

Every signal must have:
```python
Signal(
    company_name="Acme Corp",           # Required
    company_domain="acme.com",          # Optional, can be ""
    category="company_funding",         # or "company_hiring"
    signal_type="funding",              # or "hiring"
    source="my_scraper",                # Your scraper identifier
    source_url="https://...",           # Link to original
    title="Acme Corp raises $10M",      # Human-readable
    signal_date="2026-02-19",           # ISO format
    data={                              # Source-specific fields
        "amount": "10M",
        "round": "Series A",
        # or for hiring:
        "job_count": 5,
        "job_titles": ["Engineer", "PM"],
    },
)
```

## Tips

- Start simple - scrape one page type first
- Use `--no-headless` to watch the browser while debugging
- Rate limit with `asyncio.sleep(self.request_delay)` between requests
- Log progress so you can debug issues
- Handle timeouts gracefully - some pages are slow
- Check existing scrapers for patterns before writing new code
- For API-based sources (like Welcome to the Jungle), no browser needed
