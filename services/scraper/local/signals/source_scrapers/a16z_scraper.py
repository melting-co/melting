"""
A16Z Signal Scraper - Extracts hiring signals from the a16z portfolio jobs board.

This scraper:
1. Scrapes https://jobs.a16z.com/jobs for portfolio company job listings
2. Clicks "Show more jobs" up to max_clicks times to load more results
3. Groups jobs by company and returns structured hiring signals

Each signal includes job count, titles, company stage, and a16z industries.

Usage:
    from a16z_scraper import A16ZSignalScraper

    scraper = A16ZSignalScraper()
    signals = await scraper.scrape()

    print(f"Found {len(signals)} signals")
"""

import asyncio
import logging
import re
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional

from playwright.async_api import async_playwright, Page

from .models import Signal

logger = logging.getLogger(__name__)

JOBS_URL = "https://jobs.a16z.com/jobs"


@dataclass
class A16ZJobListing:
    """A single job listing from the a16z jobs board."""
    title: str
    job_url: str
    company_name: str
    company_page_url: str  # https://jobs.a16z.com/jobs/{slug}
    location: Optional[str] = None
    stage: Optional[str] = None
    industries: list[str] = field(default_factory=list)
    posted_time: Optional[str] = None


@dataclass
class A16ZCompanyJobs:
    """Aggregated jobs for a single a16z portfolio company."""
    company_name: str
    company_page_url: str
    jobs: list[A16ZJobListing] = field(default_factory=list)

    @property
    def job_count(self) -> int:
        return len(self.jobs)

    @property
    def job_titles(self) -> list[str]:
        return [job.title for job in self.jobs]

    @property
    def stage(self) -> Optional[str]:
        for job in self.jobs:
            if job.stage:
                return job.stage
        return None

    @property
    def industries(self) -> list[str]:
        seen = set()
        result = []
        for job in self.jobs:
            for ind in job.industries:
                if ind not in seen:
                    seen.add(ind)
                    result.append(ind)
        return result

    @property
    def locations(self) -> list[str]:
        seen = set()
        result = []
        for job in self.jobs:
            if job.location and job.location not in seen:
                seen.add(job.location)
                result.append(job.location)
        return result


class A16ZSignalScraper:
    """
    Scraper for extracting hiring signals from the a16z portfolio jobs board.

    Loads jobs by clicking "Show more jobs" and groups them by company.
    Returns one hiring signal per company.
    """

    def __init__(
        self,
        headless: bool = True,
        request_delay: float = 1.5,
    ):
        self.headless = headless
        self.request_delay = request_delay
        self.source = "a16z"

    async def scrape(
        self,
        max_clicks: int = 10,
        min_jobs_per_company: int = 1,
    ) -> list[dict]:
        """
        Scrape a16z jobs board for hiring signals.

        Args:
            max_clicks: Maximum number of "Show more jobs" clicks (30 jobs per click)
            min_jobs_per_company: Minimum jobs to create a signal for a company

        Returns:
            List of signal dicts ready for webhook upload
        """
        logger.info(f"Starting a16z scraper (max_clicks={max_clicks})")

        async with async_playwright() as p:
            browser = await p.chromium.launch(headless=self.headless)
            page = await browser.new_page()

            try:
                jobs = await self._scrape_jobs(page, max_clicks=max_clicks)
            finally:
                await browser.close()

        logger.info(f"Scraped {len(jobs)} total job listings")

        companies = self._group_by_company(jobs)
        logger.info(f"Found {len(companies)} unique companies")

        companies = [c for c in companies if c.job_count >= min_jobs_per_company]
        logger.info(f"{len(companies)} companies have >= {min_jobs_per_company} jobs")

        signals = []
        for company in companies:
            signal = self._create_signal(company)
            signals.append(signal.to_dict())
            logger.info(f"  Created signal for {company.company_name} ({company.job_count} jobs)")

        logger.info(f"Scraping complete. Found {len(signals)} signals.")
        return signals

    async def _scrape_jobs(
        self,
        page: Page,
        max_clicks: int,
    ) -> list[A16ZJobListing]:
        """Load jobs page and click 'Show more jobs' up to max_clicks times."""
        logger.info(f"Loading {JOBS_URL}")
        await page.goto(JOBS_URL, wait_until="domcontentloaded", timeout=30000)
        await asyncio.sleep(2)

        # Click "Show more jobs" up to max_clicks times
        for i in range(max_clicks):
            btn = await page.query_selector('button:has-text("Show more jobs")')
            if not btn:
                logger.info(f"No more 'Show more jobs' button after {i} clicks")
                break
            await btn.click()
            await asyncio.sleep(self.request_delay)
            job_cards = await page.query_selector_all('.job-list-job')
            logger.info(f"  Click {i + 1}/{max_clicks}: {len(job_cards)} jobs loaded")

        return await self._extract_jobs(page)

    async def _extract_jobs(self, page: Page) -> list[A16ZJobListing]:
        """Extract job data from all loaded job cards."""
        job_cards = await page.query_selector_all('.job-list-job')
        logger.info(f"Extracting data from {len(job_cards)} job cards")

        jobs = []
        for card in job_cards:
            try:
                job = await self._parse_job_card(card)
                if job:
                    jobs.append(job)
            except Exception as e:
                logger.debug(f"Error parsing job card: {e}")
                continue

        return jobs

    async def _parse_job_card(self, card) -> Optional[A16ZJobListing]:
        """Parse a single .job-list-job element."""
        company_el = await card.query_selector('.job-list-job-company-link')
        title_el = await card.query_selector('.job-list-job-title a')

        if not company_el or not title_el:
            return None

        company_name = (await company_el.inner_text()).strip()
        company_href = await company_el.get_attribute('href')  # e.g. /jobs/cx2
        if not company_name or not company_href:
            return None

        job_title = (await title_el.inner_text()).strip()
        job_url = await title_el.get_attribute('href') or ''

        company_page_url = f"https://jobs.a16z.com{company_href}"

        # Location
        location_el = await card.query_selector('.job-list-badge-locations')
        location = (await location_el.inner_text()).strip() if location_el else None

        # Company stage + size
        stage_el = await card.query_selector('.job-list-badge-stages')
        stage = (await stage_el.inner_text()).strip() if stage_el else None

        # a16z industries (AI, American Dynamism, etc.)
        industry_el = await card.query_selector('.job-list-badge-industries')
        industries = []
        if industry_el:
            raw = (await industry_el.inner_text()).strip()
            industries = [i.strip() for i in raw.split(',') if i.strip()]

        # Posted time
        posted_el = await card.query_selector('.job-list-badge-posted')
        posted_time = (await posted_el.inner_text()).strip() if posted_el else None

        return A16ZJobListing(
            title=job_title,
            job_url=job_url,
            company_name=company_name,
            company_page_url=company_page_url,
            location=location,
            stage=stage,
            industries=industries,
            posted_time=posted_time,
        )

    def _group_by_company(self, jobs: list[A16ZJobListing]) -> list[A16ZCompanyJobs]:
        """Group job listings by company, sorted by job count descending."""
        company_map: dict[str, A16ZCompanyJobs] = {}

        for job in jobs:
            key = job.company_page_url
            if key not in company_map:
                company_map[key] = A16ZCompanyJobs(
                    company_name=job.company_name,
                    company_page_url=job.company_page_url,
                )
            company_map[key].jobs.append(job)

        return sorted(company_map.values(), key=lambda c: c.job_count, reverse=True)

    def _create_signal(self, company: A16ZCompanyJobs) -> Signal:
        """Create a hiring signal from a company's job listings."""
        data: dict = {
            "new_jobs_count": company.job_count,
            "job_titles": company.job_titles[:10],
            "a16z_company_url": company.company_page_url,
        }

        if company.stage:
            data["stage"] = company.stage
        if company.industries:
            data["a16z_industries"] = company.industries
        if company.locations:
            data["locations"] = company.locations[:5]

        title = f"{company.company_name} is hiring: {company.job_count} new positions"

        return Signal(
            company_name=company.company_name,
            company_domain="",  # Users link via "Find company" in UI
            category="company_hiring",
            signal_type="hiring",
            source=self.source,
            source_url=company.company_page_url,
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

    parser = argparse.ArgumentParser(description="A16Z Jobs Signal Scraper")
    parser.add_argument("--clicks", type=int, default=10,
                        help="Number of 'Show more jobs' clicks (30 jobs per click, default: 10)")
    parser.add_argument("--min-jobs", type=int, default=1,
                        help="Minimum jobs per company for a signal (default: 1)")
    parser.add_argument("--output", default=None,
                        help="Output JSON file (default: stdout)")
    parser.add_argument("--no-headless", action="store_true",
                        help="Run browser in visible mode")

    args = parser.parse_args()

    scraper = A16ZSignalScraper(headless=not args.no_headless)
    signals = await scraper.scrape(
        max_clicks=args.clicks,
        min_jobs_per_company=args.min_jobs,
    )

    print(f"Found {len(signals)} signals")
    output = json.dumps(signals, indent=2)

    if args.output:
        with open(args.output, "w") as f:
            f.write(output)
        print(f"Wrote to {args.output}")
    else:
        print(output)


if __name__ == "__main__":
    asyncio.run(main())
