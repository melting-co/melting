"""
Welcome to the Jungle Signal Scraper - Extracts hiring signals from WTTJ.

This scraper:
1. Scrapes https://www.welcometothejungle.com/en/jobs for job listings
2. Extracts job title, company name, work type, and location
3. Groups jobs by company and returns structured hiring signals

Usage:
    from welcome_to_the_jungle_scraper import WelcomeToTheJungleSignalScraper

    scraper = WelcomeToTheJungleSignalScraper()
    signals = await scraper.scrape()

    # Returns list of signal dicts ready for upload
    print(f"Found {len(signals)} signals")
"""

import asyncio
import logging
import re
from collections import defaultdict
from datetime import datetime
from typing import Optional

from playwright.async_api import async_playwright, Page

from .models import Signal

logger = logging.getLogger(__name__)

JOBS_URL = "https://www.welcometothejungle.com/en/jobs"


class WelcomeToTheJungleSignalScraper:
    """
    Scraper for extracting hiring signals from Welcome to the Jungle.

    Uses infinite scroll to load all job listings, then extracts
    company and job data via JavaScript DOM evaluation.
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
        self.source = "welcometothejungle"

    async def _scroll_to_load_all(self, page: Page, max_scrolls: int = 100) -> int:
        """
        Scroll down to load more jobs (infinite scroll).

        Args:
            page: Playwright page
            max_scrolls: Maximum number of scroll attempts

        Returns:
            Number of unique job hrefs found after scrolling
        """
        logger.info("Scrolling to load all job listings...")

        previous_count = 0
        no_change_count = 0

        for i in range(max_scrolls):
            # Count unique job hrefs
            current_count = await page.evaluate("""
                () => {
                    const jobLinks = document.querySelectorAll('a[href*="/en/jobs/"]');
                    const uniqueJobs = new Set();
                    for (const link of jobLinks) {
                        const href = link.getAttribute('href');
                        if (href) uniqueJobs.add(href);
                    }
                    return uniqueJobs.size;
                }
            """)

            if current_count == previous_count:
                no_change_count += 1
                if no_change_count >= 10:
                    logger.info(
                        f"No new jobs after {i + 1} scrolls, stopping at {current_count} jobs"
                    )
                    break
            else:
                no_change_count = 0
                if i % 10 == 0:
                    logger.info(f"Scroll {i + 1}: {current_count} jobs loaded")

            previous_count = current_count

            # Scroll down
            await page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
            await asyncio.sleep(0.7)

        return previous_count

    async def scrape(
        self,
        max_scrolls: int = 100,
        min_jobs_per_company: int = 1,
    ) -> list[dict]:
        """
        Scrape Welcome to the Jungle for hiring signals.

        Args:
            max_scrolls: Maximum scroll attempts to load jobs
            min_jobs_per_company: Minimum jobs to create a signal for a company

        Returns:
            List of signal dicts ready for webhook upload
        """
        logger.info("Starting Welcome to the Jungle scraper")
        logger.info(f"Max scrolls: {max_scrolls}, min jobs per company: {min_jobs_per_company}")

        signals = []

        async with async_playwright() as p:
            browser = await p.chromium.launch(headless=self.headless)
            page = await browser.new_page()

            try:
                # Navigate to the jobs page with fallback
                logger.info(f"Navigating to {JOBS_URL}")
                try:
                    await page.goto(JOBS_URL, wait_until="networkidle", timeout=30000)
                except Exception:
                    logger.warning("networkidle timed out, falling back to domcontentloaded")
                    await page.goto(JOBS_URL, wait_until="domcontentloaded", timeout=30000)
                    await asyncio.sleep(3)

                # Scroll to load all job listings
                await self._scroll_to_load_all(page, max_scrolls)

                # Extract all job and company data via JS
                logger.info("Extracting job and company data...")
                raw_jobs = await page.evaluate("""
                    () => {
                        const results = [];

                        // Find all job links
                        const jobLinks = document.querySelectorAll('a[href*="/en/jobs/"]');

                        for (const jobLink of jobLinks) {
                            const jobHref = jobLink.getAttribute('href');
                            if (!jobHref) continue;

                            // Get job title from h2 or h3 inside the link
                            let title = '';
                            const heading = jobLink.querySelector('h2, h3');
                            if (heading) {
                                title = heading.innerText?.trim() || '';
                            } else {
                                title = jobLink.innerText?.trim() || '';
                            }
                            if (!title) continue;

                            // Walk up to 6 parent levels to find the card container
                            // that also holds a company link
                            let container = jobLink.parentElement;
                            let companyLink = null;
                            for (let i = 0; i < 6 && container; i++) {
                                companyLink = container.querySelector('a[href*="/en/companies/"]');
                                if (companyLink) break;
                                container = container.parentElement;
                            }

                            if (!companyLink) continue;

                            const companyHref = companyLink.getAttribute('href');
                            if (!companyHref) continue;

                            // Extract company name from the company link
                            let companyName = '';
                            const companyHeading = companyLink.querySelector('h2, h3');
                            if (companyHeading) {
                                companyName = companyHeading.innerText?.trim() || '';
                            } else {
                                companyName = companyLink.innerText?.trim() || '';
                            }
                            if (!companyName) continue;

                            // Build full company URL
                            const companyUrl = 'https://www.welcometothejungle.com' + companyHref;

                            // Extract work type from container text
                            let workType = '';
                            if (container) {
                                const containerText = container.innerText || '';
                                if (containerText.match(/\\bRemote\\b/i)) {
                                    workType = 'Remote';
                                } else if (containerText.match(/\\bHybrid\\b/i)) {
                                    workType = 'Hybrid';
                                } else if (containerText.match(/\\bOn-site\\b/i)) {
                                    workType = 'On-site';
                                }
                            }

                            // Extract location ("City, Country" pattern)
                            let location = '';
                            if (container) {
                                const containerText = container.innerText || '';
                                const locMatch = containerText.match(/([A-Z][a-zA-Z\\s]+,\\s*[A-Z][a-zA-Z\\s]+)/);
                                if (locMatch) {
                                    location = locMatch[1].trim();
                                }
                            }

                            results.push({
                                title: title,
                                jobHref: jobHref,
                                companyName: companyName,
                                companyUrl: companyUrl,
                                workType: workType,
                                location: location,
                            });
                        }

                        return results;
                    }
                """)

                logger.info(f"Extracted {len(raw_jobs)} raw job entries")

                # Group jobs by company URL
                company_map: dict[str, dict] = {}
                for job in raw_jobs:
                    key = job["companyUrl"]
                    if key not in company_map:
                        company_map[key] = {
                            "company_name": job["companyName"],
                            "company_wttj_url": job["companyUrl"],
                            "jobs": [],
                        }
                    company_map[key]["jobs"].append(job)

                # Sort companies by job count descending
                companies = sorted(
                    company_map.values(),
                    key=lambda c: len(c["jobs"]),
                    reverse=True,
                )

                logger.info(f"Found {len(companies)} unique companies")

                # Filter and create signals
                for company in companies:
                    if len(company["jobs"]) < min_jobs_per_company:
                        continue

                    signal = self._create_hiring_signal(company)
                    signals.append(signal.to_dict())
                    logger.info(
                        f"  Created signal for {company['company_name']} "
                        f"({len(company['jobs'])} jobs)"
                    )

            finally:
                await browser.close()

        logger.info(f"Scraping complete. Found {len(signals)} signals.")
        return signals

    def _create_hiring_signal(self, company: dict) -> Signal:
        """Create a hiring signal from grouped company job data."""
        jobs = company["jobs"]
        job_count = len(jobs)

        # Collect job titles (limit to 10)
        job_titles = list(dict.fromkeys(j["title"] for j in jobs))[:10]

        # Categorize by work type
        work_types: defaultdict[str, int] = defaultdict(int)
        for job in jobs:
            if job["workType"]:
                work_types[job["workType"]] += 1

        # Collect unique locations (limit to 5)
        locations = list(dict.fromkeys(j["location"] for j in jobs if j["location"]))[:5]

        data: dict = {
            "new_jobs_count": job_count,
            "job_titles": job_titles,
            "wttj_company_url": company["company_wttj_url"],
        }
        if work_types:
            data["jobs_by_work_type"] = dict(work_types)
        if locations:
            data["locations"] = locations

        title = f"{company['company_name']} is hiring: {job_count} new positions"

        return Signal(
            company_name=company["company_name"],
            company_domain="",  # Users link via "Find company" in UI
            category="company_hiring",
            signal_type="hiring",
            source=self.source,
            source_url=company["company_wttj_url"],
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

    parser = argparse.ArgumentParser(description="Welcome to the Jungle Signal Scraper")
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

    scraper = WelcomeToTheJungleSignalScraper(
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
