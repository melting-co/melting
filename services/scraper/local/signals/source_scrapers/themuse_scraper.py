"""
The Muse Signal Scraper - Extracts hiring signals from themuse.com.

This scraper:
1. Calls The Muse public REST API (no auth required)
2. Scans N pages of jobs (20 per page), filtering to recent postings
3. Groups jobs by company and returns one hiring signal per company

Key findings:
- Endpoint: GET https://www.themuse.com/api/public/jobs
- No auth required (500 req/hr unauthenticated; pass api_key for 3600/hr)
- 485K+ total jobs, 20 per page
- Jobs sorted by "trendiness/newness" — NOT by date; recent jobs scattered throughout
- Must scan N pages and filter by publication_date
- Fields: id, name, publication_date, locations[], levels[], categories[], refs.landing_page, company.name, company.short_name
- Company profile URL: https://www.themuse.com/companies/{short_name}

Deduplication: source_url embeds a hash of the company's sorted recent job titles.
Same job set → same hash → DB ON CONFLICT blocks re-insert.

Usage:
    from local.signals.source_scrapers.themuse_scraper import TheMuseSignalScraper

    scraper = TheMuseSignalScraper()
    signals = await scraper.scrape(days=7, pages=30)
    print(f"Found {len(signals)} signals")
"""

import asyncio
import hashlib
import logging
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from typing import Optional

import httpx

from .models import Signal

logger = logging.getLogger(__name__)

BASE_URL = "https://www.themuse.com"
API_URL = f"{BASE_URL}/api/public/jobs"

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/130.0.0.0 Safari/537.36"
    ),
    "Accept": "application/json",
    "Referer": "https://www.themuse.com/jobs",
}


class TheMuseSignalScraper:
    """
    Scraper for hiring signals from The Muse public jobs API.

    The Muse is a career platform with curated employer profiles. Companies
    on The Muse actively invest in employer branding and talent acquisition.

    Since the API does not support date-sorted results, we scan a fixed
    number of pages and filter by publication_date.
    """

    def __init__(self, request_delay: float = 0.1):
        self.request_delay = request_delay
        self.source = "themuse"

    async def scrape(
        self,
        days: int = 7,
        pages: int = 30,
        min_jobs_per_company: int = 1,
    ) -> list[dict]:
        """
        Scrape The Muse for hiring signals.

        Args:
            days: Only include companies with at least one job posted within
                  this many days. 0 = include all scanned jobs.
            pages: Number of API pages to scan (20 jobs each). Recent jobs
                   are scattered throughout results, so more pages = better
                   coverage. Default 30 = 600 jobs scanned.
            min_jobs_per_company: Minimum recent jobs to emit a signal.

        Returns:
            List of signal dicts ready for webhook upload.
        """
        logger.info(f"Starting The Muse scraper (days={days}, pages={pages})")

        cutoff = (
            datetime.now(timezone.utc) - timedelta(days=days) if days > 0 else None
        )

        jobs = await self._fetch_pages(pages)
        logger.info(f"Fetched {len(jobs)} jobs across {pages} pages")

        if cutoff:
            jobs = [j for j in jobs if j["pub_date"] and j["pub_date"] >= cutoff]
            logger.info(f"After date filter: {len(jobs)} jobs within last {days} days")

        companies = self._group_by_company(jobs)
        logger.info(f"Found {len(companies)} unique companies")

        signals = []
        for company_jobs in companies.values():
            if len(company_jobs) < min_jobs_per_company:
                continue
            signal = self._create_signal(company_jobs)
            signals.append(signal.to_dict())
            logger.debug(
                f"  Signal: {company_jobs[0]['company_name']} ({len(company_jobs)} jobs)"
            )

        logger.info(f"Scraping complete. Found {len(signals)} signals.")
        return signals

    async def _fetch_pages(self, pages: int) -> list[dict]:
        """Fetch N pages from the API and return parsed job records."""
        all_jobs: list[dict] = []

        async with httpx.AsyncClient(
            headers=HEADERS, timeout=20.0, follow_redirects=True
        ) as client:
            for page in range(pages):
                jobs = await self._fetch_page(client, page)
                if not jobs:
                    logger.info(f"No jobs on page {page}, stopping")
                    break
                all_jobs.extend(jobs)
                logger.debug(f"Page {page}: {len(jobs)} jobs fetched")

                if self.request_delay > 0:
                    await asyncio.sleep(self.request_delay)

        return all_jobs

    async def _fetch_page(
        self, client: httpx.AsyncClient, page: int
    ) -> list[dict]:
        """Fetch one page of jobs and return parsed records."""
        try:
            response = await client.get(
                API_URL,
                params={"page": page, "descending": "true"},
            )
            response.raise_for_status()
        except httpx.HTTPStatusError as e:
            logger.warning(f"HTTP {e.response.status_code} on page {page}")
            return []
        except Exception as e:
            logger.warning(f"Request error on page {page}: {e}")
            return []

        data = response.json()
        results = data["results"]
        if not results:
            return []

        jobs = []
        for item in results:
            parsed = self._parse_job(item)
            if parsed:
                jobs.append(parsed)

        return jobs

    def _parse_job(self, item: dict) -> Optional[dict]:
        """Parse one API job record into a normalized job dict."""
        job_id = item.get("id")
        name = (item.get("name") or "").strip()
        company = item.get("company") or {}
        company_name = (company.get("name") or "").strip()
        company_short = (company.get("short_name") or "").strip()
        pub_date_str = item.get("publication_date") or ""
        refs = item.get("refs") or {}
        landing_page = refs.get("landing_page") or ""

        locations = [
            loc["name"] for loc in (item.get("locations") or []) if loc.get("name")
        ]
        levels = [
            lv["name"] for lv in (item.get("levels") or []) if lv.get("name")
        ]

        if not name or not company_name or not job_id:
            return None

        pub_date: Optional[datetime] = None
        if pub_date_str:
            try:
                pub_date = datetime.fromisoformat(pub_date_str.replace("Z", "+00:00"))
            except ValueError as e:
                logger.warning(f"Failed to parse publication_date '{pub_date_str}': {e}")

        signal_date = (
            pub_date.strftime("%Y-%m-%d")
            if pub_date
            else datetime.now().strftime("%Y-%m-%d")
        )

        return {
            "job_id": job_id,
            "job_title": name,
            "company_name": company_name,
            "company_short": company_short,
            "source_url": landing_page,
            "pub_date": pub_date,
            "signal_date": signal_date,
            "locations": locations,
            "levels": levels,
        }

    def _group_by_company(self, jobs: list[dict]) -> dict[str, list[dict]]:
        """Group jobs by company short name (stable identifier)."""
        grouped: dict[str, list[dict]] = defaultdict(list)
        for job in jobs:
            key = job["company_short"] or job["company_name"].lower()
            grouped[key].append(job)
        return dict(grouped)

    def _job_set_hash(self, jobs: list[dict]) -> str:
        """Hash sorted job titles to detect when a company's job set changes."""
        content = "|".join(sorted(j["job_title"] for j in jobs))
        return hashlib.sha256(content.encode()).hexdigest()[:12]

    def _create_signal(self, jobs: list[dict]) -> Signal:
        """Create one hiring signal from a company's recent job listings."""
        first = jobs[0]
        company_name = first["company_name"]
        company_short = first["company_short"]

        signal_date = max(j["signal_date"] for j in jobs)

        job_titles = list(dict.fromkeys(j["job_title"] for j in jobs))[:10]

        all_locations = []
        seen_locations: set[str] = set()
        for j in jobs:
            for loc in j["locations"]:
                if loc not in seen_locations:
                    all_locations.append(loc)
                    seen_locations.add(loc)
        locations = all_locations[:5]

        all_levels = []
        seen_levels: set[str] = set()
        for j in jobs:
            for lvl in j["levels"]:
                if lvl not in seen_levels:
                    all_levels.append(lvl)
                    seen_levels.add(lvl)
        levels = all_levels[:3]

        data: dict = {
            "job_count": len(jobs),
            "job_titles": job_titles,
        }
        if locations:
            data["locations"] = locations
        if levels:
            data["levels"] = levels

        job_hash = self._job_set_hash(jobs)
        company_profile_url = f"{BASE_URL}/companies/{company_short}"
        source_url = f"{company_profile_url}#{job_hash}"

        position_word = "position" if len(jobs) == 1 else "positions"
        title = f"{company_name} is hiring: {len(jobs)} {position_word} on The Muse"

        return Signal(
            company_name=company_name,
            company_domain="",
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
        format="%(asctime)s - %(levelname)s - %(message)s",
    )

    parser = argparse.ArgumentParser(description="The Muse Signal Scraper")
    parser.add_argument(
        "--days",
        type=int,
        default=7,
        help="Include jobs posted within N days (0 = all, default: 7)",
    )
    parser.add_argument(
        "--pages",
        type=int,
        default=30,
        help="Number of API pages to scan (20 jobs each, default: 30)",
    )
    parser.add_argument(
        "--min-jobs",
        type=int,
        default=1,
        help="Minimum recent jobs per company to emit a signal (default: 1)",
    )
    parser.add_argument(
        "--output",
        default=None,
        help="Output JSON file (default: stdout)",
    )

    args = parser.parse_args()

    scraper = TheMuseSignalScraper()
    signals = await scraper.scrape(
        days=args.days,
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
