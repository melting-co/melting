---
name: add-signal-source
description: Add a new signal source/scraper to find funding or hiring signals. Use when adding scrapers for new websites to discover company signals.
---

# Add Signal Source

This skill guides adding new signal scrapers to `services/scraper/local/signals/source_scrapers/`.

When starting, announce: "Using add-signal-source skill"

## Workflow Phases

1. **Explore** - Use Playwright MCP to understand the source's page structure
2. **Evaluate** - Determine if the data is valuable and scrapable
3. **Implement** - Write a scraper file following existing patterns
4. **Register** - Add the scraper to the pipeline
5. **Test** - Run the scraper and verify output

## Phase 1: Explore the Source

Use Playwright MCP tools to explore the source website:

1. Navigate: `mcp__playwright__browser_navigate` with the source URL
2. Snapshot: `mcp__playwright__browser_snapshot` to see page structure
3. Identify data patterns:
   - For funding: company names, amounts, rounds, dates, article URLs
   - For hiring: company names, job titles, job counts, job URLs
4. Test extraction: `mcp__playwright__browser_evaluate` with JavaScript to extract sample data
5. Check pagination: click through pages to verify consistency

Key questions to answer:
- What CSS selectors identify the data?
- Is there pagination? URL params or AJAX?
- Does it need JavaScript rendering (Playwright) or plain HTTP (httpx)?
- Are there dates for time-based filtering?

## Phase 2: Evaluate the Data

Before writing a scraper, evaluate:

**Signal Quality**
- Does the source provide company names?
- Can we extract company domains/websites?
- Are there dates for filtering?
- Is the data unique vs existing scrapers?

**Technical Feasibility**
- Is the site scrapable (no heavy anti-bot)?
- Is the page structure consistent?

**Value Assessment**
- How many signals per day/week?
- Geographic or industry focus?
- Does it fill a gap?

If the source doesn't meet criteria, report findings and stop.

## Phase 3: Implement the Scraper

Create `services/scraper/local/signals/source_scrapers/[source]_scraper.py`.

Read these files for reference:
- `venturefizz_scraper.py` - Simple Playwright hiring scraper
- `techcrunch_scraper.py` - RSS + httpx (no browser)
- `models.py` - Signal dataclass
- `utils.py` - Shared utilities

### Required Structure

```python
"""
[SourceName] Signal Scraper - [Brief description].
"""

import asyncio
import logging
from dataclasses import dataclass
from datetime import datetime
from typing import Optional

from playwright.async_api import async_playwright, Page
from playwright.async_api import TimeoutError as PlaywrightTimeoutError

from .models import Signal
from .utils import extract_domain

logger = logging.getLogger(__name__)

BASE_URL = "https://..."


@dataclass
class [SourceName]Item:
    """Intermediate data structure."""
    title: str
    url: str
    company_name: str


class [SourceName]SignalScraper:
    def __init__(self, headless: bool = True, request_delay: float = 1.5):
        self.headless = headless
        self.request_delay = request_delay
        self.source = "[source_identifier]"

    async def scrape(self, days: int = 7) -> list[dict]:
        """Main entry point. Returns list of signal dicts."""
        signals = []
        async with async_playwright() as p:
            browser = await p.chromium.launch(headless=self.headless)
            page = await browser.new_page()
            try:
                items = await self._scrape_items(page, days)
                for item in items:
                    signal = self._create_signal(item)
                    if signal:
                        signals.append(signal.to_dict())
            finally:
                await browser.close()
        return signals

    async def _scrape_items(self, page: Page, days: int) -> list:
        """Extract items using page.evaluate JavaScript."""
        # Navigate with timeout handling
        # Use page.evaluate() for extraction
        # Rate limit with asyncio.sleep(self.request_delay)
        pass

    def _create_signal(self, item) -> Optional[Signal]:
        """Convert item to Signal."""
        return Signal(
            company_name=item.company_name,
            company_domain="",
            category="company_funding",  # or "company_hiring"
            signal_type="funding",  # or "hiring"
            source=self.source,
            source_url=item.url,
            title="...",
            signal_date=datetime.now().strftime("%Y-%m-%d"),
            data={},
        )


async def main():
    """Standalone runner with argparse."""
    pass

if __name__ == "__main__":
    asyncio.run(main())
```

### Key Patterns

1. Use `utils.py`: `extract_domain()`, `parse_funding_amount()`, `parse_funding_round()`
2. Use `Signal` from `models.py` - always call `.to_dict()` when returning
3. Rate limit: `await asyncio.sleep(self.request_delay)` between pages
4. Error handling: catch `PlaywrightTimeoutError`, log and continue

## Phase 4: Register the Scraper

### 1. Export from `__init__.py`

Edit `services/scraper/local/signals/source_scrapers/__init__.py`:
```python
from .[source]_scraper import [SourceName]SignalScraper
```

### 2. Add to pipeline registry

Edit `services/scraper/local/signals/pipeline.py`:
```python
from .source_scrapers import [SourceName]SignalScraper

SCRAPERS["[source_identifier]"] = ScraperConfig(
    scraper_class=[SourceName]SignalScraper,
    enabled=True,
    default_kwargs={},
    uses_browser=True,  # False for httpx-based scrapers
)
```

### 3. Add scraper-specific logic if needed

If unique `scrape()` signature, add handling in `run_scraper()`.

## Phase 5: Test the Scraper

```bash
cd services/scraper

# Standalone test with visible browser
python -m local.signals.source_scrapers.[source]_scraper --no-headless

# Via pipeline
python -m local.signals.pipeline --source [source_identifier] --scrape-only --no-headless
```

Verify output has:
- Valid company_name
- Correct category and signal_type
- Proper source identifier
- Valid source_url

## Reference Scrapers

| Scraper | Type | Notes |
|---------|------|-------|
| `venturefizz_scraper.py` | Hiring | Simple Playwright pattern |
| `techcrunch_scraper.py` | Funding | RSS + httpx (no browser) |
| `builtin_scraper.py` | Both | Multiple regions |
| `startups_gallery_scraper.py` | Both | Multi-page with external links |
