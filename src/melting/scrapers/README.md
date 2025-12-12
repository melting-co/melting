# Scrapers

External source scrapers for the Daily Intelligence Pipeline. Discovers companies from funding news, job postings, and other hiring signals.

## Architecture

```
scrapers/
├── base_scraper.py              # Abstract base class (template method pattern)
├── startups_gallery/            # startups.gallery implementation
│   ├── scraper.py               # StartupsGalleryScraper
│   └── helpers.py               # Slug matching, domain extraction
└── utils/                       # Shared utilities
    ├── playwright_browser.py    # Browser lifecycle management
    ├── page_extractor.py        # Content extraction from pages
    └── pagination_helpers.py    # Load more / infinite scroll handling
```

## How It Works

1. **Incremental scraping** - Each scraper tracks its last run time in `scraper_state` table
2. **Domain extraction** - Scrapers extract company domains during scraping (while browser is open)
3. **Deduplication** - Items without domains are excluded; duplicates handled downstream

## Creating a New Scraper

### 1. Implement BaseScraper

```python
from datetime import datetime
from typing import Any, Dict, List

from melting.scrapers.base_scraper import BaseScraper


class MySourceScraper(BaseScraper):
    """Scraper for mysource.com"""

    @property
    def scraper_name(self) -> str:
        return "my_source"  # Unique identifier for scraper_state table

    async def scrape_items(self, cutoff_time: datetime) -> List[Dict[str, Any]]:
        """
        Scrape items newer than cutoff_time.

        Returns:
            List of dicts with required fields:
            - name: Company name
            - domain: Company domain (e.g., 'stripe.com')
            - source: Source identifier (e.g., 'my_source_funding')
            - event_date: datetime of the event

            Optional fields:
            - funding_amount, funding_round, etc.
        """
        items = []

        # Your scraping logic here...
        # Use PlaywrightBrowser for browser automation
        # Filter by cutoff_time
        # Extract domains while browser is open

        return items
```

### 2. Register in Pipeline

Add your scraper to `tasks/daily_intelligence/scrape_and_queue.py`:

```python
from melting.scrapers.my_source.scraper import MySourceScraper

# In main():
scrapers = [
    StartupsGalleryScraper(),
    MySourceScraper(),  # Add here
]
```

### 3. Initialize Scraper State (Optional)

For first run, the scraper will look back 24 hours by default. To customize, add to migration:

```sql
INSERT INTO scraper_state (scraper_name, last_successful_run_at)
VALUES ('my_source', NOW() - INTERVAL '7 days');
```

## Utilities

### PlaywrightBrowser

Async context manager for browser lifecycle with rate limiting:

```python
from melting.scrapers.utils.playwright_browser import PlaywrightBrowser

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
from melting.scrapers.utils.page_extractor import extract_page_content

content = await extract_page_content(page, include_links=True)
# Returns: {"url": "...", "title": "...", "text": "...", "links": [...]}
```

### Pagination Helpers

Handle "Load More" buttons and infinite scroll:

```python
from melting.scrapers.utils.pagination_helpers import paginate_with_button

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
