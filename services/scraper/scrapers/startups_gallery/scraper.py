"""
Startups Gallery Scraper

Scrapes startups.gallery for:
- News page: Funding announcements with direct company profile links
- Jobs page: Job postings with company names (requires slug matching)

NOTE: This is a STATELESS scraper. It receives cutoff_time as a parameter
and returns items. The caller (Cloud Run) handles persistence.
"""

import asyncio
import re
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from playwright.async_api import TimeoutError as PlaywrightTimeoutError

from core.infrastructure.logging import logger
from scrapers.playwright.page_extractor import extract_page_content
from scrapers.playwright.pagination_helpers import paginate_with_button
from scrapers.playwright.playwright_browser import PlaywrightBrowser
from scrapers.startups_gallery.utils import (
    extract_company_name_from_job_text,
    find_company_profile,
    get_company_domain_from_profile,
)

SCRAPER_NAME = "startups_gallery"


class StartupsGalleryScraper:
    """
    Scraper for startups.gallery news and jobs pages.

    Scrapes two sources:
    - /news: Funding announcements (direct profile links)
    - /jobs: Job postings (requires slug matching to find profiles)

    This is a STATELESS scraper - receives cutoff_time as parameter,
    returns items. No database calls.
    """

    def _parse_date(self, text: str) -> Optional[datetime]:
        """
        Parse date from startups.gallery format.

        Formats:
            "Dec 11, 2025" (with comma)
            "Dec 11 2025" (without comma)
            "Posted on Dec 11, 2025"

        Args:
            text: Text containing date

        Returns:
            datetime object or None if parsing fails
        """
        # Extract date pattern: "Month Day, Year" or "Month Day Year"
        pattern = r'(\w+)\s+(\d{1,2}),?\s+(\d{4})'
        match = re.search(pattern, text)

        if not match:
            return None

        month_str, day_str, year_str = match.groups()

        # Try abbreviated month first (Dec), then full month (December)
        for fmt in ["%b %d %Y", "%B %d %Y"]:
            try:
                date_string = f"{month_str} {day_str} {year_str}"
                parsed = datetime.strptime(date_string, fmt)
                # Make timezone-aware (UTC) for comparison with DB timestamps
                return parsed.replace(tzinfo=timezone.utc)
            except ValueError:
                continue

        return None

    async def scrape(self, cutoff_time: datetime) -> List[Dict[str, Any]]:
        """
        Scrape startups.gallery for items newer than cutoff_time.

        STATELESS: Receives cutoff_time, returns items. No database calls.

        Args:
            cutoff_time: Only return items newer than this time

        Returns:
            List of items with domains ready for queueing:
            [
                {
                    "name": "Acme Corp",
                    "slug": "acme-corp",
                    "domain": "acme.com",
                    "source": "startups_gallery_news",
                    "event_date": "2025-12-21T00:00:00Z",
                    "funding_amount": "50M",
                    "funding_round": "Series B"
                },
                ...
            ]
        """
        logger.info(f"[{SCRAPER_NAME}] Starting scrape with cutoff: {cutoff_time}")

        items = await self._scrape_items(cutoff_time)
        logger.info(f"[{SCRAPER_NAME}] Found {len(items)} items with domains")

        return items

    async def _scrape_items(self, cutoff_time: datetime) -> List[Dict[str, Any]]:
        """
        Scrape news and jobs pages for items newer than cutoff.

        Extracts domains while browser is open for efficiency.

        Args:
            cutoff_time: Only return items newer than this time

        Returns:
            List of items with name, slug, domain, source, event_date
        """
        async with PlaywrightBrowser(headless=True) as browser:
            page = await browser.new_page()

            # Scrape both pages
            news_items = await self._scrape_news_page(page, cutoff_time)
            jobs_items = await self._scrape_jobs_page(page, cutoff_time)

            all_items = news_items + jobs_items
            logger.info(
                f"[{SCRAPER_NAME}] News: {len(news_items)}, Jobs: {len(jobs_items)}"
            )

            # Extract domains while browser is still open
            items_with_domains = []
            for item in all_items:
                domain = await get_company_domain_from_profile(page, item['slug'])
                if domain:
                    item['domain'] = domain
                    items_with_domains.append(item)
                else:
                    logger.warning(
                        f"[{SCRAPER_NAME}] Failed to extract domain for {item['name']}"
                    )
                # Rate limiting between profile visits
                await asyncio.sleep(1.0)

            logger.info(
                f"[{SCRAPER_NAME}] {len(items_with_domains)}/{len(all_items)} items with domains"
            )

            return items_with_domains

    async def _scrape_news_page(
        self,
        page,
        cutoff_time: datetime
    ) -> List[Dict[str, Any]]:
        """
        Scrape news page for funding announcements.

        News page has direct links to company profiles (/companies/{slug}).
        """
        await page.goto("https://startups.gallery/news", wait_until='networkidle')
        logger.debug(f"[{SCRAPER_NAME}] Loaded news page")

        content = await extract_page_content(page, include_links=True)

        items = []
        seen_slugs = set()

        for link in content['links']:
            if '/companies/' not in link['href']:
                continue

            slug = link['href'].split('/companies/')[-1]
            if slug in seen_slugs:
                continue

            company_name = link['text']

            # Find date in surrounding text
            event_date = self._find_date_for_company(content['text'], company_name)

            if not event_date:
                continue

            # Filter by cutoff (compare dates only since parsed dates lack time precision)
            if event_date.date() < cutoff_time.date():
                continue

            seen_slugs.add(slug)

            # Extract funding info if available
            funding_info = self._extract_funding_info(content['text'], company_name)

            items.append({
                'name': company_name,
                'slug': slug,
                'source': 'startups_gallery_news',
                'event_date': event_date.isoformat(),
                'funding_amount': funding_info['amount'],
                'funding_round': funding_info['round'],
            })

            logger.debug(f"[{SCRAPER_NAME}] News: {company_name} ({event_date.date()})")

        return items

    async def _scrape_jobs_page(
        self,
        page,
        cutoff_time: datetime
    ) -> List[Dict[str, Any]]:
        """
        Scrape jobs page for job postings.

        Jobs page requires slug matching to find company profiles.
        """
        await page.goto("https://startups.gallery/jobs", wait_until='networkidle')
        logger.debug(f"[{SCRAPER_NAME}] Loaded jobs page")

        # Wait for jobs to load
        try:
            await page.wait_for_selector('h2', timeout=10000)
        except PlaywrightTimeoutError:
            logger.warning(f"[{SCRAPER_NAME}] No jobs found on page (timeout waiting for h2)")
            return []
        except Exception as e:
            logger.error(f"[{SCRAPER_NAME}] Failed to load jobs page: {e}", exc_info=True)
            return []

        # Load more jobs
        await paginate_with_button(page, 'text=Load More', max_pages=5)

        content = await extract_page_content(page, include_links=True)

        items = []
        seen_names = set()

        for link in content['links']:
            text = link['text']

            # Job listings have " · Posted on " format
            if ' · Posted on ' not in text:
                continue

            # Parse posted date
            posted_date = self._parse_date(text)
            if not posted_date:
                continue

            # Filter by cutoff (compare dates only since parsed dates lack time precision)
            if posted_date.date() < cutoff_time.date():
                continue

            # Extract company name
            company_name = extract_company_name_from_job_text(text)
            if not company_name or company_name in seen_names:
                continue

            # Find company profile via slug matching
            slug = await find_company_profile(page, company_name)
            if not slug:
                logger.debug(f"[{SCRAPER_NAME}] No profile found for: {company_name}")
                continue

            seen_names.add(company_name)

            items.append({
                'name': company_name,
                'slug': slug,
                'source': 'startups_gallery_jobs',
                'event_date': posted_date.isoformat(),
            })

            logger.debug(f"[{SCRAPER_NAME}] Jobs: {company_name} ({posted_date.date()})")

            # Rate limiting between profile lookups
            await asyncio.sleep(0.5)

        return items

    def _find_date_for_company(self, page_text: str, company_name: str) -> Optional[datetime]:
        """Find the date associated with a company in page text."""
        lines = page_text.split('\n')

        for i, line in enumerate(lines):
            if company_name in line:
                # Get surrounding context
                context = ' '.join(lines[max(0, i-2):min(len(lines), i+5)])
                event_date = self._parse_date(context)
                if event_date:
                    return event_date

        return None

    def _extract_funding_info(self, page_text: str, company_name: str) -> Dict[str, Optional[str]]:
        """Extract funding amount and round from page text."""
        lines = page_text.split('\n')

        for i, line in enumerate(lines):
            if company_name in line:
                context = ' '.join(lines[max(0, i-2):min(len(lines), i+5)])

                # Pattern: "$75M · Series B"
                funding_match = re.search(r'\$([0-9.]+[MB])\s*·\s*([^·\n]+)', context)

                if funding_match:
                    return {
                        'amount': funding_match.group(1),
                        'round': funding_match.group(2).strip(),
                    }

        return {'amount': None, 'round': None}


# Singleton instance
startups_gallery_scraper = StartupsGalleryScraper()
