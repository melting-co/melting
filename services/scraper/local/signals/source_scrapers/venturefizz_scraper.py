"""
VentureFizz Signal Scraper - Extracts hiring signals from VentureFizz jobs page.

This scraper:
1. Scrapes venturefizz.com/jobs page for job listings
2. Groups jobs by company
3. Creates one hiring signal per company with job count and titles
4. Returns structured signals ready for webhook upload

Note: VentureFizz does not display posted dates on job listings, so date filtering
is not supported. Use --pages to control how many pages to scrape.

Usage:
    from local.signals.venturefizz_scraper import VentureFizzSignalScraper

    scraper = VentureFizzSignalScraper()
    signals = await scraper.scrape(pages=3)

    # Returns list of signal dicts ready for upload
    print(f"Found {len(signals)} signals")
"""

import asyncio
import logging
import re
from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional
from urllib.parse import urljoin

from playwright.async_api import async_playwright, Page
from playwright.async_api import TimeoutError as PlaywrightTimeoutError

from .models import Signal
from .utils import extract_domain

logger = logging.getLogger(__name__)

BASE_URL = "https://venturefizz.com"


@dataclass
class VentureFizzJob:
    """A job listing from VentureFizz jobs page."""
    title: str
    job_url: str
    company_name: str
    company_slug: str
    job_function: Optional[str] = None


@dataclass
class VentureFizzCompanyJobs:
    """Aggregated jobs for a single company."""
    company_name: str
    company_slug: str
    jobs: list[VentureFizzJob] = field(default_factory=list)

    @property
    def job_count(self) -> int:
        return len(self.jobs)

    @property
    def job_titles(self) -> list[str]:
        return [job.title for job in self.jobs]

    @property
    def job_functions(self) -> set[str]:
        return {job.job_function for job in self.jobs if job.job_function}


class VentureFizzSignalScraper:
    """
    Scraper for extracting hiring signals from VentureFizz.

    VentureFizz is a Boston/Northeast-focused tech and startup community.
    The jobs page lists positions from local tech companies.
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
        self.source = "venturefizz"

    async def scrape(
        self,
        pages: int = 3,
        min_jobs_per_company: int = 1,
    ) -> list[dict]:
        """
        Scrape VentureFizz for hiring signals.

        Note: VentureFizz does not display posted dates, so all jobs from
        the specified number of pages will be included regardless of age.

        Args:
            pages: Number of pages to scrape (50 jobs per page)
            min_jobs_per_company: Minimum jobs to create a signal for a company

        Returns:
            List of signal dicts ready for webhook upload
        """
        logger.info(f"Starting VentureFizz scraper")
        logger.info(f"Scraping {pages} pages, min {min_jobs_per_company} jobs per company")

        signals = []

        async with async_playwright() as p:
            browser = await p.chromium.launch(headless=self.headless)
            page = await browser.new_page()

            try:
                # Step 1: Scrape jobs from jobs pages
                jobs = await self._scrape_jobs_list(page, max_pages=pages)
                logger.info(f"Found {len(jobs)} total job listings")

                # Step 2: Group jobs by company
                companies = self._group_jobs_by_company(jobs)
                logger.info(f"Found {len(companies)} unique companies")

                # Step 3: Filter companies by minimum job count
                companies = [c for c in companies if c.job_count >= min_jobs_per_company]
                logger.info(f"{len(companies)} companies have >= {min_jobs_per_company} jobs")

                # Step 4: Create signals from job data
                for i, company in enumerate(companies, 1):
                    logger.info(
                        f"Processing company {i}/{len(companies)}: "
                        f"{company.company_name} ({company.job_count} jobs)"
                    )

                    signal = self._create_hiring_signal(company)
                    if signal:
                        signals.append(signal.to_dict())
                        logger.info(f"  Created hiring signal for {signal.company_name}")

            finally:
                await browser.close()

        logger.info(f"Scraping complete. Found {len(signals)} signals.")
        return signals

    async def _scrape_jobs_list(
        self,
        page: Page,
        max_pages: int = 3,
    ) -> list[VentureFizzJob]:
        """Scrape jobs from the VentureFizz jobs pages."""
        jobs = []
        seen_urls = set()

        for page_num in range(1, max_pages + 1):
            # Build URL - page 1 has no page parameter
            if page_num == 1:
                url = f"{BASE_URL}/jobs/?filter-orderby=newest"
            else:
                url = f"{BASE_URL}/jobs/page/{page_num}/?filter-orderby=newest"

            logger.info(f"Scraping jobs page {page_num}: {url}")

            try:
                await page.goto(url, wait_until="networkidle", timeout=30000)
            except PlaywrightTimeoutError:
                logger.warning(f"Timeout loading jobs page {page_num}, trying with domcontentloaded")
                try:
                    await page.goto(url, wait_until="domcontentloaded", timeout=30000)
                    await asyncio.sleep(2)
                except Exception as e:
                    logger.error(f"Error loading jobs page {page_num}: {e}")
                    break

            # Extract jobs using JavaScript for reliable extraction
            page_jobs = await self._extract_jobs_from_page(page, seen_urls)
            jobs.extend(page_jobs)

            logger.info(f"  Found {len(page_jobs)} jobs on page {page_num}")

            # Check if we've reached the last page
            if len(page_jobs) == 0:
                logger.info("  No more jobs found, stopping pagination")
                break

            await asyncio.sleep(self.request_delay)

        return jobs

    async def _extract_jobs_from_page(
        self,
        page: Page,
        seen_urls: set[str],
    ) -> list[VentureFizzJob]:
        """
        Extract job listings from the current page.

        VentureFizz job listing structure:
        - article element contains:
          - Company name in h3 > a[href*="/company/"]
          - Job title in h2 > a[href*="/job/"]
          - Location as text (e.g., "Boston, MA", "Remote")
          - Job function as link (e.g., "Software Engineering & QA")
          - Optional "Remote" badge
        """
        raw_jobs = await page.evaluate("""
            () => {
                const jobs = [];

                // Find all article elements (job cards)
                const articles = document.querySelectorAll('article');

                for (const article of articles) {
                    // Get company link
                    const companyLink = article.querySelector('h3 a[href*="/company/"]');
                    if (!companyLink) continue;

                    const companyName = companyLink.textContent.trim();
                    const companyHref = companyLink.getAttribute('href');
                    const companySlug = companyHref.split('/company/').pop().replace(/\\/$/, '');

                    // Get job title link
                    const jobLink = article.querySelector('h2 a[href*="/job/"]');
                    if (!jobLink) continue;

                    const jobTitle = jobLink.textContent.trim();
                    const jobUrl = jobLink.getAttribute('href');

                    // Get job function from category link
                    let jobFunction = null;
                    const categoryLink = article.querySelector('a[href*="/job-category/"]');
                    if (categoryLink) {
                        jobFunction = categoryLink.textContent.trim();
                    }

                    jobs.push({
                        job_title: jobTitle,
                        job_url: jobUrl,
                        company_name: companyName,
                        company_slug: companySlug,
                        job_function: jobFunction
                    });
                }

                return jobs;
            }
        """)

        jobs = []
        for raw in raw_jobs:
            job_url = raw['job_url']

            # Skip duplicates
            if job_url in seen_urls:
                continue
            seen_urls.add(job_url)

            # Build full URL if relative
            if not job_url.startswith('http'):
                job_url = urljoin(BASE_URL, job_url)

            job = VentureFizzJob(
                title=raw['job_title'],
                job_url=job_url,
                company_name=raw['company_name'],
                company_slug=raw['company_slug'],
                job_function=raw['job_function'],
            )
            jobs.append(job)

        return jobs

    def _group_jobs_by_company(
        self,
        jobs: list[VentureFizzJob],
    ) -> list[VentureFizzCompanyJobs]:
        """Group job listings by company."""
        company_map: dict[str, VentureFizzCompanyJobs] = {}

        for job in jobs:
            key = job.company_slug
            if key not in company_map:
                company_map[key] = VentureFizzCompanyJobs(
                    company_name=job.company_name,
                    company_slug=job.company_slug,
                )
            company_map[key].jobs.append(job)

        # Sort by job count descending
        return sorted(company_map.values(), key=lambda c: c.job_count, reverse=True)

    def _create_hiring_signal(
        self,
        company: VentureFizzCompanyJobs,
    ) -> Signal:
        """
        Create a hiring signal from job listings.

        Note: company_domain is left empty - users link via "Find company" in UI.
        """
        # Build the data dict
        data = {
            "job_count": company.job_count,
            "job_titles": company.job_titles[:10],  # Limit to 10 titles
            "venturefizz_company_url": f"{BASE_URL}/company/{company.company_slug}/",
        }

        # Add job functions if available
        if company.job_functions:
            data["job_functions"] = list(company.job_functions)

        # Create title
        position_word = "position" if company.job_count == 1 else "positions"
        title = f"{company.company_name} is hiring: {company.job_count} open {position_word}"

        return Signal(
            company_name=company.company_name,
            company_domain="",  # Users link via "Find company" in UI
            category="company_hiring",
            signal_type="new_jobs",
            source=self.source,
            source_url=f"{BASE_URL}/company/{company.company_slug}/",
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
        format="%(asctime)s - %(levelname)s - %(message)s"
    )

    parser = argparse.ArgumentParser(description="VentureFizz Signal Scraper")
    parser.add_argument(
        "--pages", type=int, default=3,
        help="Number of pages to scrape (50 jobs per page, default: 3)"
    )
    parser.add_argument(
        "--min-jobs", type=int, default=1,
        help="Minimum jobs per company to create a signal (default: 1)"
    )
    parser.add_argument(
        "--output", default=None,
        help="Output JSON file (default: stdout)"
    )
    parser.add_argument(
        "--no-headless", action="store_true",
        help="Run browser in visible mode"
    )

    args = parser.parse_args()

    scraper = VentureFizzSignalScraper(
        headless=not args.no_headless,
    )

    signals = await scraper.scrape(
        pages=args.pages,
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
