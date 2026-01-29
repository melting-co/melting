"""
Startups Gallery Signal Scraper - Extracts funding and hiring signals from startups.gallery.

This scraper:
1. Scrapes startups.gallery/news page for funding announcements
2. Scrapes startups.gallery/jobs page for hiring signals
3. Extracts source URLs (original article links from Reuters, TechCrunch, etc.)
4. Visits company profile pages to get website domains
5. Returns structured signals ready for webhook upload

Usage:
    from local.signals.startups_gallery_scraper import StartupsGallerySignalScraper

    scraper = StartupsGallerySignalScraper()

    # Scrape funding signals only
    signals = await scraper.scrape(days=7, signal_type="funding")

    # Scrape hiring signals only
    signals = await scraper.scrape(days=7, signal_type="hiring")

    # Scrape both funding and hiring signals
    signals = await scraper.scrape(days=7, signal_type="all")

    # Returns list of signal dicts ready for upload
    print(f"Found {len(signals)} signals")
"""

import asyncio
import logging
import re
from datetime import datetime
from typing import Optional
from urllib.parse import urlparse

from playwright.async_api import async_playwright, Page
from playwright.async_api import TimeoutError as PlaywrightTimeoutError

from .models import Signal
from .utils import is_within_days

logger = logging.getLogger(__name__)


class StartupsGallerySignalScraper:
    """
    Scraper for extracting funding and hiring signals from startups.gallery.

    Scrapes:
    - /news page for funding announcements with source URLs
    - /jobs page for companies actively hiring

    Visits company profiles to get website domains.
    """

    def __init__(
        self,
        headless: bool = True,
        request_delay: float = 1.5,
    ):
        """
        Initialize the scraper.

        Args:
            headless: Run browser in headless mode
            request_delay: Seconds to wait between requests (rate limiting)
        """
        self.headless = headless
        self.request_delay = request_delay
        self.source = "startups_gallery"

    async def scrape(
        self,
        days: int = 7,
        max_pages: int = 10,
        signal_type: str = "all",
    ) -> list[dict]:
        """
        Scrape startups.gallery for signals.

        Args:
            days: Only include events from the last N days
            max_pages: Maximum number of "Load More" clicks to perform
            signal_type: Type of signals to scrape - "funding", "hiring", or "all"

        Returns:
            List of signal dicts ready for webhook upload
        """
        if signal_type not in ("funding", "hiring", "all"):
            raise ValueError(f"Invalid signal_type: {signal_type}. Must be 'funding', 'hiring', or 'all'")

        logger.info(f"Starting Startups Gallery scraper (type={signal_type})")
        logger.info(f"Looking back {days} days, max {max_pages} pages")

        signals = []

        async with async_playwright() as p:
            browser = await p.chromium.launch(headless=self.headless)
            page = await browser.new_page()

            try:
                # Scrape funding signals from news page
                if signal_type in ("funding", "all"):
                    funding_signals = await self._scrape_funding_signals(page, days, max_pages)
                    signals.extend(funding_signals)
                    logger.info(f"Found {len(funding_signals)} funding signals")

                # Scrape hiring signals from jobs page
                if signal_type in ("hiring", "all"):
                    hiring_signals = await self._scrape_hiring_signals(page, days, max_pages)
                    signals.extend(hiring_signals)
                    logger.info(f"Found {len(hiring_signals)} hiring signals")

            finally:
                await browser.close()

        logger.info(f"Scraping complete. Found {len(signals)} total signals.")
        return signals

    async def _scrape_funding_signals(
        self,
        page: Page,
        days: int,
        max_pages: int,
    ) -> list[dict]:
        """Scrape funding signals from the news page."""
        funding_items = await self._scrape_news_page(page, max_pages=max_pages)
        logger.info(f"Found {len(funding_items)} funding items on news page")

        signals = []
        for i, item in enumerate(funding_items, 1):
            logger.info(f"Processing funding {i}/{len(funding_items)}: {item['company_name']}...")

            # Check date filter
            if item.get('signal_date') and not is_within_days(item['signal_date'], days):
                logger.info(f"  Skipping - older than {days} days")
                continue

            # Get domain from company profile
            domain = await self._get_domain_from_profile(page, item['slug'])
            if not domain:
                logger.warning(f"  Could not extract domain for {item['company_name']}")
                continue

            # Create signal
            signal = self._create_funding_signal(item, domain)
            if signal:
                signals.append(signal.to_dict())
                amount_str = signal.data['amount'] if 'amount' in signal.data else 'N/A'
                logger.info(f"  Created funding signal: {signal.company_name} - {amount_str}")

            await asyncio.sleep(self.request_delay)

        return signals

    async def _scrape_hiring_signals(
        self,
        page: Page,
        days: int,
        max_pages: int,
    ) -> list[dict]:
        """Scrape hiring signals from the jobs page."""
        job_items = await self._scrape_jobs_page(page, max_pages=max_pages)
        logger.info(f"Found {len(job_items)} companies with job postings")

        signals = []
        for i, item in enumerate(job_items, 1):
            logger.info(f"Processing hiring {i}/{len(job_items)}: {item['company_name']}...")

            # Check date filter (use most recent job posting date)
            if item.get('signal_date') and not is_within_days(item['signal_date'], days):
                logger.info(f"  Skipping - oldest job posting is older than {days} days")
                continue

            # Get domain from company profile if we have a slug
            domain = None
            if item.get('slug'):
                domain = await self._get_domain_from_profile(page, item['slug'])

            if not domain:
                logger.warning(f"  Could not extract domain for {item['company_name']}")
                continue

            # Create signal
            signal = self._create_hiring_signal(item, domain)
            if signal:
                signals.append(signal.to_dict())
                job_count = signal.data['job_count'] if 'job_count' in signal.data else 'N/A'
                logger.info(f"  Created hiring signal: {signal.company_name} - {job_count} jobs")

            await asyncio.sleep(self.request_delay)

        return signals

    async def _scrape_news_page(
        self,
        page: Page,
        max_pages: int = 10,
    ) -> list[dict]:
        """
        Scrape the news page for funding announcements.

        Returns list of dicts with:
        - company_name
        - slug
        - source_url (external article URL)
        - amount
        - round
        - signal_date
        - lead_investor
        """
        logger.info("Navigating to startups.gallery/news...")

        await page.goto("https://startups.gallery/news", wait_until="networkidle")

        # Wait for content to render (Framer site with client-side JS)
        try:
            await page.wait_for_selector('a[href*="/companies/"]', timeout=30000)
            await asyncio.sleep(2)  # Extra wait for full render
            logger.info("News page content rendered")
        except PlaywrightTimeoutError:
            logger.warning("No company links found on news page (timeout)")
            return []

        # Click "Load More" to get more results
        for page_num in range(max_pages - 1):
            load_more = await page.query_selector('text=Load More')
            if not load_more:
                logger.info(f"No more 'Load More' button found after page {page_num + 1}")
                break
            try:
                await load_more.click()
                await asyncio.sleep(2)  # Wait for new content
                logger.info(f"Loaded more results (page {page_num + 2})")
            except Exception as e:
                logger.warning(
                    f"Failed to click 'Load More' on page {page_num + 2}, stopping pagination: {e}"
                )
                break

        # Extract funding items from the page
        items = await self._extract_funding_items(page)
        return items

    async def _extract_funding_items(self, page: Page) -> list[dict]:
        """
        Extract funding items from the news page using JavaScript for reliable extraction.

        The page structure has rows where each row contains:
        - Company link: a[href*="/companies/"] with company name
        - Funding info: text like "$350M · Series D"
        - Date: text like "Jan 16, 2026"
        - Source link: link with text "Source" pointing to external article
        """
        # Use JavaScript to extract all funding rows with their data
        # This is more reliable than trying to navigate the DOM from Python
        raw_items = await page.evaluate("""
            () => {
                const items = [];
                const seenSlugs = new Set();

                // Find all company links
                const companyLinks = document.querySelectorAll('a[href*="/companies/"]');

                for (const link of companyLinks) {
                    const href = link.getAttribute('href');
                    if (!href || !href.includes('/companies/')) continue;

                    // Extract slug
                    const slug = href.split('/companies/').pop().replace(/\\/$/, '');
                    if (!slug || seenSlugs.has(slug)) continue;

                    // Get company name from the link text
                    const companyName = link.textContent.trim();
                    if (!companyName) continue;

                    // Navigate up to the row container (parent's parent typically)
                    let row = link.parentElement;
                    // Go up until we find a container with multiple children including the Source link
                    for (let i = 0; i < 5 && row; i++) {
                        const hasSourceLink = row.querySelector('a[href]:not([href*="startups.gallery"]):not([href^="./"])');
                        if (hasSourceLink) break;
                        row = row.parentElement;
                    }

                    if (!row) continue;

                    // Get all text content from the row
                    const rowText = row.innerText;

                    // Find the Source link (external URL)
                    let sourceUrl = null;
                    const allLinks = row.querySelectorAll('a');
                    for (const a of allLinks) {
                        const linkHref = a.getAttribute('href');
                        const linkText = a.textContent;
                        // Source link contains "Source" text and points to external URL
                        if (linkText && linkText.includes('Source') && linkHref &&
                            !linkHref.startsWith('./') && !linkHref.includes('startups.gallery')) {
                            sourceUrl = linkHref;
                            break;
                        }
                    }

                    // If no source link found with "Source" text, try to find any external link
                    if (!sourceUrl) {
                        for (const a of allLinks) {
                            const linkHref = a.getAttribute('href');
                            if (linkHref && linkHref.startsWith('http') &&
                                !linkHref.includes('startups.gallery')) {
                                sourceUrl = linkHref;
                                break;
                            }
                        }
                    }

                    seenSlugs.add(slug);

                    items.push({
                        company_name: companyName,
                        slug: slug,
                        source_url: sourceUrl,
                        row_text: rowText
                    });
                }

                return items;
            }
        """)

        # Post-process to extract structured data from row_text
        items = []
        for raw in raw_items:
            row_text = raw['row_text']

            # Extract funding amount and round (format: "$350M · Series D" or "$1.4B · Series C")
            funding_match = re.search(r'\$([0-9.]+[MBK]?)\s*·\s*([^·\n]+?)(?:\n|$)', row_text)
            amount = None
            funding_round = None
            if funding_match:
                amount = funding_match.group(1)
                funding_round = funding_match.group(2).strip()

            # Extract date (format: "Jan 16, 2026")
            signal_date = self._parse_date(row_text)

            # Extract lead investor - appears after the date in the row
            lead_investor = None
            # Pattern: date followed by newline then investor name
            investor_match = re.search(
                r'(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)\s+\d{1,2},?\s+\d{4}\n+([A-Za-z0-9][^\n]+?)(?:\n|Source|$)',
                row_text
            )
            if investor_match:
                lead_investor = investor_match.group(1).strip()

            items.append({
                'company_name': raw['company_name'],
                'slug': raw['slug'],
                'source_url': raw['source_url'],
                'amount': amount,
                'round': funding_round,
                'signal_date': signal_date,
                'lead_investor': lead_investor,
            })

            logger.debug(f"Extracted: {raw['company_name']} - ${amount} {funding_round} - {signal_date} - Source: {raw['source_url']}")

        return items

    async def _scrape_jobs_page(
        self,
        page: Page,
        max_pages: int = 10,
    ) -> list[dict]:
        """
        Scrape the jobs page for companies with recent job postings.

        Returns list of dicts with:
        - company_name
        - slug (if found)
        - job_count
        - job_titles (list of job titles)
        - signal_date (most recent posting date)
        - locations (list of job locations)
        """
        logger.info("Navigating to startups.gallery/jobs...")

        await page.goto("https://startups.gallery/jobs", wait_until="networkidle")

        # Wait for job listings to render (Framer site with client-side JS)
        job_selector = 'a[href*="ashbyhq.com"], a[href*="greenhouse.io"], a[href*="lever.co"]'
        try:
            await page.wait_for_selector(job_selector, timeout=30000)
            await asyncio.sleep(2)  # Extra wait for full render
            logger.info("Jobs page content rendered")
        except PlaywrightTimeoutError:
            logger.warning("No job listings found on jobs page (timeout)")
            return []

        # Click "Load More" to get more results
        for page_num in range(max_pages - 1):
            load_more = await page.query_selector('text=Load More')
            if not load_more:
                logger.info(f"No more 'Load More' button found after page {page_num + 1}")
                break
            try:
                await load_more.click()
                await asyncio.sleep(2)  # Wait for new content
                logger.info(f"Loaded more jobs (page {page_num + 2})")
            except Exception as e:
                logger.warning(
                    f"Failed to click 'Load More' on page {page_num + 2}, stopping pagination: {e}"
                )
                break

        # Extract job items from the page
        items = await self._extract_job_items(page)
        return items

    async def _extract_job_items(self, page: Page) -> list[dict]:
        """
        Extract job listings from the jobs page and group by company.

        Job listing format:
        - Job title heading (h2)
        - Company · Location · Posted on Date

        Returns aggregated data per company.
        """
        # Use JavaScript to extract all job listings
        raw_jobs = await page.evaluate("""
            () => {
                const jobs = [];

                // Find all job links (to ATS platforms)
                const jobLinks = document.querySelectorAll('a[href*="ashbyhq.com"], a[href*="greenhouse.io"], a[href*="lever.co"], a[href*="dover.com"], a[href*="workable.com"]');

                for (const link of jobLinks) {
                    const href = link.getAttribute('href');
                    if (!href) continue;

                    // Get job title from h2 inside the link
                    const titleEl = link.querySelector('h2');
                    const jobTitle = titleEl ? titleEl.textContent.trim() : null;
                    if (!jobTitle) continue;

                    // Get the paragraph with company info: "Company · Location · Posted on Date"
                    const paragraph = link.querySelector('p');
                    const infoText = paragraph ? paragraph.textContent.trim() : '';

                    // Parse: "Company · Location · Posted on Date"
                    const parts = infoText.split(' · ');
                    if (parts.length < 3) continue;

                    const companyName = parts[0].trim();
                    const location = parts[1].trim();
                    // Posted date is in the last part: "Posted on Jan 17, 2026"
                    const postedText = parts.slice(2).join(' · ');

                    if (!companyName) continue;

                    jobs.push({
                        job_title: jobTitle,
                        company_name: companyName,
                        location: location,
                        posted_text: postedText,
                        job_url: href
                    });
                }

                return jobs;
            }
        """)

        # Group jobs by company
        companies: dict[str, dict] = {}
        for job in raw_jobs:
            company_name = job['company_name']

            if company_name not in companies:
                companies[company_name] = {
                    'company_name': company_name,
                    'job_count': 0,
                    'job_titles': [],
                    'locations': set(),
                    'dates': [],
                    'job_urls': [],
                }

            companies[company_name]['job_count'] += 1
            companies[company_name]['job_titles'].append(job['job_title'])
            companies[company_name]['locations'].add(job['location'])
            companies[company_name]['job_urls'].append(job['job_url'])

            # Parse the posted date
            posted_date = self._parse_date(job['posted_text'])
            if posted_date:
                companies[company_name]['dates'].append(posted_date)

        # Convert to list and find company slugs
        items = []
        for company_name, data in companies.items():
            # Determine most recent posting date
            signal_date = None
            if data['dates']:
                signal_date = max(data['dates'])  # Most recent date

            # Try to find company slug by searching for company profile link
            slug = self._slugify_company_name(company_name)

            items.append({
                'company_name': company_name,
                'slug': slug,
                'job_count': data['job_count'],
                'job_titles': data['job_titles'][:5],  # Limit to 5 job titles
                'locations': list(data['locations']),
                'signal_date': signal_date,
                'job_urls': data['job_urls'][:3],  # Limit to 3 job URLs
            })

            logger.debug(f"Extracted company: {company_name} - {data['job_count']} jobs")

        # Sort by job count descending
        items.sort(key=lambda x: x['job_count'], reverse=True)
        return items

    def _slugify_company_name(self, name: str) -> str:
        """
        Convert company name to a slug for profile lookup.

        Examples:
            "Clear Street" -> "clear-street"
            "ElevenLabs" -> "elevenlabs"
        """
        # Lowercase and replace spaces/special chars with hyphens
        slug = name.lower()
        slug = re.sub(r'[^a-z0-9]+', '-', slug)
        slug = slug.strip('-')
        return slug

    def _parse_date(self, text: str) -> Optional[str]:
        """
        Parse date from startups.gallery format to ISO date string.

        Handles formats like:
        - "Jan 16, 2026"
        - "Dec 11, 2025"

        Returns:
            ISO format date string (YYYY-MM-DD) or None
        """
        if not text:
            return None

        # Pattern: "Month Day, Year"
        pattern = r'(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)\s+(\d{1,2}),?\s+(\d{4})'
        match = re.search(pattern, text)

        if not match:
            return None

        month_str, day_str, year_str = match.groups()

        try:
            date_string = f"{month_str} {day_str} {year_str}"
            parsed = datetime.strptime(date_string, "%b %d %Y")
            return parsed.strftime("%Y-%m-%d")
        except ValueError:
            return None

    async def _get_domain_from_profile(self, page: Page, slug: str) -> Optional[str]:
        """
        Extract domain from company profile page.

        Visits the company profile and extracts the domain from the
        "Visit Website" link.

        Args:
            page: Playwright page instance
            slug: Company slug (e.g., 'parloa')

        Returns:
            Clean domain (e.g., 'parloa.com') or None
        """
        try:
            url = f"https://startups.gallery/companies/{slug}"
            await page.goto(url, wait_until="networkidle", timeout=15000)

            # Wait for the Visit Website link
            try:
                await page.wait_for_selector('a:has-text("Visit Website")', timeout=5000)
            except PlaywrightTimeoutError:
                logger.debug(f"No 'Visit Website' link found for {slug}")
                return None

            # Extract the website URL using JavaScript
            website_url = await page.evaluate("""
                () => {
                    const link = Array.from(document.querySelectorAll('a')).find(
                        a => a.textContent.includes('Visit Website')
                    );
                    return link ? link.href : null;
                }
            """)

            if not website_url:
                return None

            return self._extract_domain(website_url)

        except PlaywrightTimeoutError:
            logger.debug(f"Timeout loading profile for {slug}")
            return None
        except Exception as e:
            logger.warning(f"Error extracting domain for {slug}: {e}")
            return None

    def _extract_domain(self, url: str) -> Optional[str]:
        """
        Extract clean domain from URL.

        Examples:
            'https://www.parloa.com/' -> 'parloa.com'
            'https://higgsfield.ai/welcome' -> 'higgsfield.ai'
        """
        if not url:
            return None

        try:
            parsed = urlparse(url)
            domain = parsed.netloc

            # Remove 'www.' prefix
            if domain.startswith("www."):
                domain = domain[4:]

            # Validate it looks like a domain
            if domain and "." in domain:
                return domain.lower()

            return None
        except Exception:
            return None

    def _create_funding_signal(
        self,
        item: dict,
        domain: str,
    ) -> Optional[Signal]:
        """Create a funding signal from extracted data."""

        company_name = item['company_name']
        if not company_name or not domain:
            return None

        # Build the data dict
        data = {}

        if item.get('amount'):
            data["amount"] = item['amount']
        if item.get('round'):
            data["round"] = item['round']
        if item.get('lead_investor'):
            data["lead_investor"] = item['lead_investor']

        # Store startups.gallery URL as reference
        data["startups_gallery_url"] = f"https://startups.gallery/companies/{item['slug']}"

        # Determine signal date
        signal_date = item.get('signal_date')
        if not signal_date:
            signal_date = datetime.now().strftime("%Y-%m-%d")

        # Build title
        title_parts = [company_name]
        if item.get('amount'):
            title_parts.append(f"raises ${item['amount']}")
        if item.get('round'):
            title_parts.append(item['round'])
        title = " ".join(title_parts)

        # Source URL is the external article URL (key feature)
        # Fall back to startups.gallery URL if no source found
        source_url = item.get('source_url') or data["startups_gallery_url"]

        return Signal(
            company_name=company_name,
            company_domain=domain,
            category="company_funding",
            signal_type="funding",
            source=self.source,
            source_url=source_url,
            title=title,
            signal_date=signal_date,
            data=data,
        )

    def _create_hiring_signal(
        self,
        item: dict,
        domain: str,
    ) -> Optional[Signal]:
        """Create a hiring signal from extracted job data."""

        company_name = item['company_name']
        if not company_name or not domain:
            return None

        # Build the data dict
        data = {
            "job_count": item['job_count'],
        }

        if item.get('job_titles'):
            data["job_titles"] = item['job_titles']
        if item.get('locations'):
            data["locations"] = item['locations']
        if item.get('job_urls'):
            data["sample_job_urls"] = item['job_urls']

        # Company-specific URL on startups.gallery
        company_url = f"https://startups.gallery/companies/{item['slug']}"
        data["startups_gallery_url"] = company_url

        # Determine signal date (most recent job posting)
        signal_date = item.get('signal_date')
        if not signal_date:
            signal_date = datetime.now().strftime("%Y-%m-%d")

        # Build title
        job_count = item['job_count']
        position_word = "position" if job_count == 1 else "positions"
        title = f"{company_name} is hiring ({job_count} open {position_word})"

        # Source URL must be unique per company (used for deduplication)
        source_url = company_url

        return Signal(
            company_name=company_name,
            company_domain=domain,
            category="company_hiring",
            signal_type="hiring",
            source=self.source,
            source_url=source_url,
            title=title,
            signal_date=signal_date,
            data=data,
        )


async def main():
    """Run the scraper as a standalone script."""
    import argparse
    import json

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s - %(levelname)s - %(message)s"
    )

    parser = argparse.ArgumentParser(description="Startups Gallery Signal Scraper")
    parser.add_argument("--type", choices=["funding", "hiring", "all"], default="all",
                        help="Signal type to scrape: funding, hiring, or all (default: all)")
    parser.add_argument("--days", type=int, default=7,
                        help="Days to look back (default: 7)")
    parser.add_argument("--pages", type=int, default=3,
                        help="Number of 'Load More' pages to load (default: 3)")
    parser.add_argument("--output", default=None,
                        help="Output JSON file (default: stdout)")
    parser.add_argument("--no-headless", action="store_true",
                        help="Run browser in visible mode")

    args = parser.parse_args()

    scraper = StartupsGallerySignalScraper(
        headless=not args.no_headless,
    )

    signals = await scraper.scrape(
        days=args.days,
        max_pages=args.pages,
        signal_type=args.type,
    )

    output = json.dumps(signals, indent=2)

    if args.output:
        with open(args.output, "w") as f:
            f.write(output)
        print(f"Wrote {len(signals)} signals to {args.output}")
    else:
        print(output)


if __name__ == "__main__":
    asyncio.run(main())
