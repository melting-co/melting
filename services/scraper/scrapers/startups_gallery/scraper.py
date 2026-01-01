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
                f"[{SCRAPER_NAME}] Found {len(news_items)} companies from funding news, "
                f"{len(jobs_items)} companies from job postings"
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
                f"[{SCRAPER_NAME}] Extracted domains for {len(items_with_domains)}/{len(all_items)} companies"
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
        Note: This is a Framer site that renders content client-side via JavaScript.
        """
        await page.goto("https://startups.gallery/news", wait_until='networkidle')
        logger.debug(f"[{SCRAPER_NAME}] Loaded news page, waiting for JS rendering...")

        try:
            await page.wait_for_selector('a[href*="/companies/"]', timeout=30000)
            await asyncio.sleep(2)
            logger.debug(f"[{SCRAPER_NAME}] News page content rendered")
        except PlaywrightTimeoutError:
            logger.warning(f"[{SCRAPER_NAME}] No company links found on news page (timeout after 30s)")
            return []

        content = await extract_page_content(page, include_links=True)

        company_links = [l for l in content['links'] if '/companies/' in l['href']]
        logger.info(f"[{SCRAPER_NAME}] News page: found {len(company_links)} company links")

        items = []
        seen_slugs = set()
        filtered_by_cutoff = 0
        most_recent_date = None

        for link in content['links']:
            if '/companies/' not in link['href']:
                continue

            slug = link['href'].split('/companies/')[-1]
            if slug in seen_slugs:
                continue

            company_name = link['text']

            event_date = self._find_date_for_company(content['text'], company_name)

            if not event_date:
                continue

            # Track most recent date for diagnostics
            if most_recent_date is None or event_date.date() > most_recent_date:
                most_recent_date = event_date.date()

            # Filter by cutoff (compare dates only since parsed dates lack time precision)
            if event_date.date() < cutoff_time.date():
                filtered_by_cutoff += 1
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

        logger.info(
            f"[{SCRAPER_NAME}] News results: {len(items)} unique companies with funding >= {cutoff_time.date()}, "
            f"{filtered_by_cutoff} older companies filtered out, "
            f"most recent funding date on page: {most_recent_date}"
        )

        return items

    async def _scrape_jobs_page(
        self,
        page,
        cutoff_time: datetime
    ) -> List[Dict[str, Any]]:
        """Scrape jobs page to find companies with new job postings."""
        await page.goto("https://startups.gallery/jobs", wait_until='domcontentloaded')
        logger.info(f"[{SCRAPER_NAME}] Loaded jobs page, waiting for job listings...")

        # Wait for job listings to render - links to ATS platforms
        # Note: greenhouse has both job-boards.greenhouse.io and boards.greenhouse.io
        job_selector = 'a[href*="ashbyhq.com"], a[href*="greenhouse.io"], a[href*="lever.co"], a[href*="dover.com"], a[href*="workable.com"], a[href*="breezy.hr"], a[href*="recruitee.com"]'
        try:
            await page.wait_for_selector(job_selector, timeout=30000)
            # Extra wait for content to fully render
            await asyncio.sleep(2)
            logger.info(f"[{SCRAPER_NAME}] Jobs page content rendered")
        except PlaywrightTimeoutError:
            logger.warning(f"[{SCRAPER_NAME}] Jobs page timed out waiting for job listings")
            return []

        # Load more jobs
        await paginate_with_button(page, 'text=Load More', max_pages=5)

        content = await extract_page_content(page, include_links=True)

        # Count job listings for diagnostics
        job_links = [l for l in content['links'] if ' · Posted on ' in l['text']]
        logger.info(f"[{SCRAPER_NAME}] Jobs page: found {len(job_links)} job listings")

        items = []
        seen_names = set()
        filtered_by_cutoff = 0
        no_profile_found = 0
        most_recent_date = None

        for link in content['links']:
            text = link['text']

            # Job listings have " · Posted on " format
            if ' · Posted on ' not in text:
                continue

            # Parse posted date
            posted_date = self._parse_date(text)
            if not posted_date:
                continue

            # Track most recent date for diagnostics
            if most_recent_date is None or posted_date.date() > most_recent_date:
                most_recent_date = posted_date.date()

            # Filter by cutoff 
            if posted_date.date() < cutoff_time.date():
                filtered_by_cutoff += 1
                continue

            # Extract company name
            company_name = extract_company_name_from_job_text(text)
            if not company_name or company_name in seen_names:
                continue

            # Find company profile via slug matching
            slug = await find_company_profile(page, company_name)
            if not slug:
                logger.debug(f"[{SCRAPER_NAME}] No profile found for: {company_name}")
                no_profile_found += 1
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

        # Log diagnostics
        logger.info(
            f"[{SCRAPER_NAME}] Jobs results: {len(items)} unique companies hiring (jobs posted >= {cutoff_time.date()}), "
            f"{filtered_by_cutoff} older jobs filtered out, "
            f"{no_profile_found} companies skipped (no profile found), "
            f"most recent job posting: {most_recent_date}"
        )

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
