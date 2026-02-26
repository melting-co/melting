"""
Wellfound Signal Scraper - Extracts hiring signals from Wellfound (AngelList).

This scraper:
1. Scrapes https://wellfound.com/jobs for startup job listings
2. Extracts company name, job titles, salary ranges, and locations
3. Groups jobs by company and returns structured hiring signals

Note: Wellfound uses Cloudflare protection. If blocked, the page title will
contain "Just a moment". The escalation path is playwright-stealth (not in scope).

Usage:
    from wellfound_scraper import WellfoundSignalScraper

    scraper = WellfoundSignalScraper()
    signals = await scraper.scrape()

    # Returns list of signal dicts ready for upload
    print(f"Found {len(signals)} signals")
"""

import asyncio
import logging
import re
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from typing import Optional

from playwright.async_api import async_playwright, Page
from playwright_stealth import stealth_async

from .models import Signal

# Use existing Chrome profile for authenticated sessions
CHROME_USER_DATA_DIR = Path.home() / "Library/Application Support/Google/Chrome"

logger = logging.getLogger(__name__)

JOBS_URL = "https://wellfound.com/jobs"

# Realistic browser user agent to reduce Cloudflare fingerprinting
USER_AGENT = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/121.0.0.0 Safari/537.36"
)


class WellfoundSignalScraper:
    """
    Scraper for extracting hiring signals from Wellfound.

    Uses a realistic browser context (user agent + viewport) to reduce
    Cloudflare bot detection. Checks for Cloudflare block pages.
    """

    def __init__(
        self,
        headless: bool = False,
        request_delay: float = 2.0,
        use_chrome_profile: bool = False,
    ):
        """
        Initialize the scraper.

        Args:
            headless: Run browser in headless mode (default False due to Cloudflare)
            request_delay: Seconds to wait between requests (more conservative for Wellfound)
            use_chrome_profile: Use existing Chrome profile for auth (requires Chrome to be closed).
                               Default False to allow running while Chrome is open.
        """
        self.headless = headless
        self.request_delay = request_delay
        self.use_chrome_profile = use_chrome_profile
        self.source = "wellfound"

    async def _scroll_to_load_all(self, page: Page, max_scrolls: int = 100) -> int:
        """
        Scroll down to load more jobs (infinite scroll).

        Args:
            page: Playwright page
            max_scrolls: Maximum number of scroll attempts

        Returns:
            Number of unique company hrefs found after scrolling
        """
        logger.info("Scrolling to load all job listings...")

        previous_count = 0
        no_change_count = 0

        for i in range(max_scrolls):
            # Count unique company profile links
            current_count = await page.evaluate("""
                () => {
                    const companyLinks = document.querySelectorAll('a[href*="/company/"]');
                    const uniqueCompanies = new Set();
                    for (const link of companyLinks) {
                        const href = link.getAttribute('href');
                        if (href && href.match(/\\/company\\/[^/]+$/)) {
                            uniqueCompanies.add(href);
                        }
                    }
                    return uniqueCompanies.size;
                }
            """)

            if current_count == previous_count:
                no_change_count += 1
                if no_change_count >= 10:
                    logger.info(
                        f"No new companies after {i + 1} scrolls, stopping at {current_count} companies"
                    )
                    break
            else:
                no_change_count = 0
                if i % 10 == 0:
                    logger.info(f"Scroll {i + 1}: {current_count} companies loaded")

            previous_count = current_count

            await page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
            await asyncio.sleep(0.7)

        return previous_count

    async def scrape(
        self,
        max_scrolls: int = 100,
        min_jobs_per_company: int = 1,
    ) -> list[dict]:
        """
        Scrape Wellfound for hiring signals.

        Args:
            max_scrolls: Maximum scroll attempts to load jobs
            min_jobs_per_company: Minimum jobs to create a signal for a company

        Returns:
            List of signal dicts ready for webhook upload
        """
        logger.info("Starting Wellfound scraper")
        logger.info(f"Max scrolls: {max_scrolls}, min jobs per company: {min_jobs_per_company}")

        signals = []

        async with async_playwright() as p:
            if self.use_chrome_profile and CHROME_USER_DATA_DIR.exists():
                # Use existing Chrome profile (user must close Chrome first)
                logger.info("Using existing Chrome profile for authentication")
                context = await p.chromium.launch_persistent_context(
                    user_data_dir=str(CHROME_USER_DATA_DIR),
                    channel="chrome",
                    headless=self.headless,
                    viewport={"width": 1280, "height": 900},
                )
                page = context.pages[0] if context.pages else await context.new_page()
                browser = None  # No separate browser object with persistent context
            else:
                # Fallback to fresh browser
                browser = await p.chromium.launch(headless=self.headless)
                context = await browser.new_context(
                    user_agent=USER_AGENT,
                    viewport={"width": 1280, "height": 900},
                )
                page = await context.new_page()

            # Apply stealth patches to avoid Cloudflare detection
            await stealth_async(page)

            try:
                # Navigate to jobs page
                logger.info(f"Navigating to {JOBS_URL}")
                try:
                    await page.goto(JOBS_URL, wait_until="networkidle", timeout=30000)
                except Exception:
                    logger.warning("networkidle timed out, falling back to domcontentloaded")
                    await page.goto(JOBS_URL, wait_until="domcontentloaded", timeout=30000)
                    await asyncio.sleep(3)

                # Wait for actual job content to load (Cloudflare may show challenge first)
                logger.info("Waiting for job listings to load...")
                try:
                    await page.wait_for_selector(
                        'a[href*="/jobs/"]', timeout=20000
                    )
                    logger.info("Job listings detected")
                except Exception:
                    # Check if we're stuck on Cloudflare
                    page_content = await page.content()
                    if "verifying" in page_content.lower() or "just a moment" in page_content.lower():
                        logger.warning(
                            "Cloudflare challenge detected. "
                            "Try running with headless=False or use playwright-stealth."
                        )
                    else:
                        logger.warning("No job listings found after waiting")
                    return []

                # Scroll to load all listings
                await self._scroll_to_load_all(page, max_scrolls)

                # Extract company and job data via JS
                logger.info("Extracting company and job data...")
                raw_companies = await page.evaluate("""
                    () => {
                        const results = [];
                        const processedCompanies = new Set();

                        // Find all direct company profile links: /company/slug (no trailing path)
                        const companyLinks = document.querySelectorAll('a[href*="/company/"]');

                        for (const companyLink of companyLinks) {
                            const companyHref = companyLink.getAttribute('href');
                            if (!companyHref || !companyHref.match(/\\/company\\/[^/]+$/)) continue;
                            if (processedCompanies.has(companyHref)) continue;
                            processedCompanies.add(companyHref);

                            // Extract company name from the link
                            let companyName = companyLink.innerText?.trim() || '';
                            if (!companyName) continue;

                            const companyUrl = 'https://wellfound.com' + companyHref;

                            // Walk up to 10 levels to find card container with job links
                            let container = companyLink.parentElement;
                            let foundJobs = false;
                            for (let i = 0; i < 10 && container; i++) {
                                if (container.querySelector('a[href*="/jobs/"]')) {
                                    foundJobs = true;
                                    break;
                                }
                                container = container.parentElement;
                            }

                            if (!foundJobs || !container) continue;

                            // Extract jobs from the card container
                            const jobs = [];
                            const jobLinks = container.querySelectorAll('a[href*="/jobs/"]');

                            for (const jobLink of jobLinks) {
                                const jobTitle = jobLink.innerText?.trim();
                                const jobUrl = jobLink.href;
                                if (!jobTitle || !jobUrl) continue;

                                // Get job details from surrounding context
                                let salary = '';
                                let location = '';

                                const jobCard = jobLink.closest('div') || jobLink.parentElement;
                                if (jobCard) {
                                    const text = jobCard.innerText || '';

                                    // Salary: $XXK – $XXXK pattern
                                    const salaryMatch = text.match(/\\$[\\d,]+K\\s*[–-]\\s*\\$[\\d,]+K/);
                                    if (salaryMatch) salary = salaryMatch[0];

                                    // Location
                                    const locMatch = text.match(/([A-Z][a-zA-Z\\s]+,\\s*[A-Z][a-zA-Z\\s]+)/);
                                    if (locMatch) location = locMatch[1].trim();
                                }

                                jobs.push({
                                    title: jobTitle,
                                    url: jobUrl,
                                    salary: salary,
                                    location: location,
                                });
                            }

                            if (jobs.length > 0) {
                                results.push({
                                    companyName: companyName,
                                    companyUrl: companyUrl,
                                    jobs: jobs,
                                });
                            }
                        }

                        return results;
                    }
                """)

                logger.info(f"Extracted {len(raw_companies)} companies with jobs")

                # Filter and create signals
                for company in raw_companies:
                    if len(company["jobs"]) < min_jobs_per_company:
                        continue

                    signal = self._create_hiring_signal(company)
                    signals.append(signal.to_dict())
                    logger.info(
                        f"  Created signal for {company['companyName']} "
                        f"({len(company['jobs'])} jobs)"
                    )

            finally:
                await context.close()
                if browser:
                    await browser.close()

        logger.info(f"Scraping complete. Found {len(signals)} signals.")
        return signals

    def _create_hiring_signal(self, company: dict) -> Signal:
        """Create a hiring signal from grouped company job data."""
        jobs = company["jobs"]
        job_count = len(jobs)

        # Collect job titles (limit to 10)
        job_titles = list(dict.fromkeys(j["title"] for j in jobs))[:10]

        # Collect unique salary ranges (limit to 5)
        salary_ranges = list(dict.fromkeys(j["salary"] for j in jobs if j["salary"]))[:5]

        # Collect unique locations (limit to 5)
        locations = list(dict.fromkeys(j["location"] for j in jobs if j["location"]))[:5]

        data: dict = {
            "new_jobs_count": job_count,
            "job_titles": job_titles,
            "wellfound_company_url": company["companyUrl"],
        }
        if salary_ranges:
            data["salary_ranges"] = salary_ranges
        if locations:
            data["locations"] = locations

        title = f"{company['companyName']} is hiring: {job_count} new positions"

        return Signal(
            company_name=company["companyName"],
            company_domain="",  # Users link via "Find company" in UI
            category="company_hiring",
            signal_type="hiring",
            source=self.source,
            source_url=company["companyUrl"],
            title=title,
            signal_date=datetime.now().strftime("%Y-%m-%d"),
            data=data,
        )


async def main():
    """Run the scraper as a standalone script."""
    import argparse
    import json

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s - %(levelname)s - %(message)s",
    )

    parser = argparse.ArgumentParser(description="Wellfound Signal Scraper")
    parser.add_argument(
        "--max-scrolls",
        type=int,
        default=100,
        help="Maximum scroll attempts to load jobs (default: 100)",
    )
    parser.add_argument(
        "--min-jobs",
        type=int,
        default=1,
        help="Minimum jobs per company for hiring signals (default: 1)",
    )
    parser.add_argument(
        "--output",
        default=None,
        help="Output JSON file (default: stdout)",
    )
    parser.add_argument(
        "--no-headless",
        action="store_true",
        help="Run browser in visible mode",
    )

    args = parser.parse_args()

    scraper = WellfoundSignalScraper(
        headless=not args.no_headless,
    )

    signals = await scraper.scrape(
        max_scrolls=args.max_scrolls,
        min_jobs_per_company=args.min_jobs,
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
