# Scrapers

External source scrapers for the Daily Intelligence Pipeline. Discovers companies from funding news, job postings, and other hiring signals.

## Architecture

```
scrapers/
├── startups_gallery/            # startups.gallery implementation
│   ├── scraper.py               # StartupsGalleryScraper
│   └── helpers.py               # Slug matching, domain extraction
└── infrastructure/              # Scraping infrastructure
    ├── playwright_browser.py    # Browser lifecycle management
    ├── page_extractor.py        # Content extraction from pages
    └── pagination_helpers.py    # Load more / infinite scroll handling
```

## How It Works

1. **Incremental scraping** - Each scraper tracks its last run time in `scraper_state` table
2. **Domain extraction** - Scrapers extract company domains during scraping (while browser is open)
3. **Deduplication** - Items without domains are excluded; duplicates handled downstream

## Creating a New Scraper

Use `StartupsGalleryScraper` as a template. Each scraper needs:

1. **A `run_incremental_scrape()` method** that:
   - Gets cutoff time from `scraper_state_dao`
   - Scrapes items newer than cutoff
   - Updates `scraper_state_dao` with results
   - Returns list of items with domains

2. **Register in pipeline** - Add to `tasks/daily_intelligence/scrape_and_queue.py`

Example structure:

```python
from melting.core.dao.scraper_state_dao import scraper_state_dao
from melting.core.infrastructure.logging import app_logger
from melting.scrapers.infrastructure.playwright_browser import PlaywrightBrowser

SCRAPER_NAME = "my_source"


class MySourceScraper:
    async def run_incremental_scrape(self):
        app_logger.info(f"[{SCRAPER_NAME}] Starting incremental scrape")

        cutoff_time = await scraper_state_dao.get_cutoff_time(
            SCRAPER_NAME, default_hours_ago=24
        )

        # Your scraping logic here
        async with PlaywrightBrowser(headless=True) as browser:
            page = await browser.new_page()
            items = await self._scrape(page, cutoff_time)

        await scraper_state_dao.update_last_run(
            scraper_name=SCRAPER_NAME,
            items_processed=len(items),
            items_queued=len(items)
        )

        return items
```

## Infrastructure

### PlaywrightBrowser

Async context manager for browser lifecycle with rate limiting:

```python
from melting.scrapers.infrastructure.playwright_browser import PlaywrightBrowser

async with PlaywrightBrowser(headless=True) as browser:
    page = await browser.new_page()
    await browser.navigate_with_rate_limit(page, "https://example.com")
    # ... scrape content
```

Features:
- Automatic browser launch/close
- Isolated contexts per page
- Built-in rate limiting (1 second default)
- Configurable timeouts

### Page Extractor

Extract structured content from pages:

```python
from melting.scrapers.infrastructure.page_extractor import extract_page_content

content = await extract_page_content(page, include_links=True)
# Returns: {"url": "...", "title": "...", "text": "...", "links": [...]}
```

### Pagination Helpers

Handle "Load More" buttons and infinite scroll:

```python
from melting.scrapers.infrastructure.pagination_helpers import paginate_with_button

await paginate_with_button(page, 'text=Load More', max_pages=5)
```

## Item Schema

Each scraper returns items with this structure:

```python
{
    # Required
    "name": "Stripe",                    # Company name
    "domain": "stripe.com",              # Company domain (required!)
    "source": "startups_gallery_news",   # Source identifier
    "event_date": datetime(...),         # When the event occurred

    # Optional (source-specific)
    "slug": "stripe",                    # URL slug if applicable
    "funding_amount": "75M",             # Funding amount
    "funding_round": "Series B",         # Funding round
    "profile_url": "https://...",        # Link to source profile
}
```

**Important**: Items without `domain` are excluded from the pipeline. The scraper is responsible for extracting domains during scraping.

## Database Tables

| Table | Purpose |
|-------|---------|
| `scraper_state` | Tracks last run time per scraper for incremental scraping |
| `enrichment_queue` | Queue of companies to enrich (populated by pipeline) |
| `daily_intelligence_reports` | Daily summaries shown in UI |

## Testing

```bash
# Run scraper tests
./tests/run_tests.sh --test test_startups_gallery_scraper

# Manual test run (standalone)
python -m melting.scrapers.startups_gallery.scraper
```

## Debugging

1. Check `logs/server.log` for scraper output
2. Verify `scraper_state` table for last run times:
   ```sql
   SELECT * FROM scraper_state;
   ```
3. Check `enrichment_queue` for queued items:
   ```sql
   SELECT * FROM enrichment_queue WHERE created_at::date = CURRENT_DATE;
   ```
