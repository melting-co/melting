"""
JoinRise Signal Scraper - Extracts hiring signals from joinrise.co.

This scraper:
1. Calls the public Rise API (no auth required)
2. Paginates GET /api/v1/jobs/openjobs with limit=50 per page
3. Groups jobs by company and returns structured hiring signals

Key API findings:
- Endpoint: GET https://api.joinrise.co/api/v1/jobs/openjobs
- Required params: sortedBy=createdAt&sort=desc&unique=true&isOpenJobs=true
- Max 50 jobs per page; total ~14k jobs across all pages
- Company data nested in job["owner"]: name, slug, location, sector,
  funding stage (e.g. "Series B"), teamSize, rating
- No authentication required

Usage:
    from joinrise_scraper import JoinRiseSignalScraper

    scraper = JoinRiseSignalScraper()
    signals = await scraper.scrape()

    print(f"Found {len(signals)} signals")
"""

import asyncio
import logging
from collections import defaultdict
from datetime import datetime
from typing import Optional

import httpx

from .models import Signal

logger = logging.getLogger(__name__)

API_URL = "https://api.joinrise.co/api/v1/jobs/openjobs"
PAGE_SIZE = 50

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/130.0.0.0 Safari/537.36"
    ),
    "Accept": "application/json, text/plain, */*",
    "Referer": "https://joinrise.co/",
    "Origin": "https://joinrise.co",
}

BASE_PARAMS = {
    "featured": "false",
    "isOpenJobs": "true",
    "sortedBy": "createdAt",
    "sort": "desc",
    "unique": "true",
    "limit": PAGE_SIZE,
}


class JoinRiseSignalScraper:
    """
    Scraper for extracting hiring signals from joinrise.co's public REST API.

    Paginates the open jobs feed, groups by company, and emits one hiring
    signal per company — including funding stage, sector, and team size.
    """

    def __init__(self, request_delay: float = 0.5):
        """
        Args:
            request_delay: Seconds between paginated requests
        """
        self.request_delay = request_delay
        self.source = "joinrise"

    async def scrape(
        self,
        max_pages: int = 10,
        min_jobs_per_company: int = 1,
    ) -> list[dict]:
        """
        Scrape joinrise.co for hiring signals.

        Args:
            max_pages: Pages to fetch (50 jobs/page, default 10 = ~500 jobs)
            min_jobs_per_company: Minimum jobs to emit a signal for a company

        Returns:
            List of signal dicts ready for webhook upload
        """
        logger.info(f"Starting joinrise.co scraper (max_pages={max_pages})")

        all_jobs = await self._fetch_all_jobs(max_pages)
        logger.info(f"Fetched {len(all_jobs)} total job listings")

        companies = self._group_by_company(all_jobs)
        logger.info(f"Found {len(companies)} unique companies")

        signals = []
        for jobs in companies.values():
            if len(jobs) < min_jobs_per_company:
                continue
            signal = self._create_signal(jobs)
            signals.append(signal.to_dict())
            logger.debug(f"  Signal: {jobs[0]['company_name']} ({len(jobs)} jobs)")

        logger.info(f"Scraping complete. Found {len(signals)} signals.")
        return signals

    async def _fetch_all_jobs(self, max_pages: int) -> list[dict]:
        """Paginate the API and collect all job records."""
        all_jobs: list[dict] = []
        seen_ids: set[str] = set()

        async with httpx.AsyncClient(headers=HEADERS, timeout=20.0, follow_redirects=True) as client:
            for page in range(1, max_pages + 1):
                params = {**BASE_PARAMS, "page": page}
                logger.info(f"Fetching page {page}/{max_pages}")

                try:
                    response = await client.get(API_URL, params=params)
                    response.raise_for_status()
                    data = response.json()
                except httpx.HTTPStatusError as e:
                    logger.warning(f"HTTP {e.response.status_code} on page {page}, stopping")
                    break
                except Exception as e:
                    logger.warning(f"Request error on page {page}: {e}, stopping")
                    break

                result = data.get("result") or {}
                raw_jobs = result.get("jobs") or []

                if not raw_jobs:
                    logger.info(f"No jobs on page {page}, stopping")
                    break

                new_count = 0
                for item in raw_jobs:
                    job_id = item.get("_id")
                    if job_id and job_id in seen_ids:
                        continue
                    if job_id:
                        seen_ids.add(job_id)

                    parsed = self._parse_job(item)
                    if parsed:
                        all_jobs.append(parsed)
                        new_count += 1

                logger.info(f"  Page {page}: {new_count} new jobs (total: {len(all_jobs)})")

                if len(raw_jobs) < PAGE_SIZE:
                    logger.info("Last page reached")
                    break

                if page < max_pages:
                    await asyncio.sleep(self.request_delay)

        return all_jobs

    def _parse_job(self, item: dict) -> Optional[dict]:
        """
        Parse a single joinrise.co job record into a normalized dict.

        Field paths (from API inspection):
          title        → item["title"]
          apply_url    → item["url"]
          location     → item["location"]["address"]
          department   → item["department"]
          work_type    → item["type"]
          company_name → item["owner"]["companyName"]
          company_slug → item["owner"]["slug"]
          sector       → item["owner"]["sector"]
          funding      → item["owner"]["funding"]
          team_size    → item["owner"]["teamSize"]
          company_loc  → item["owner"]["location"]
        """
        title = item.get("title")
        if not title:
            return None

        owner = item.get("owner")
        if not owner:
            return None

        company_name = owner.get("companyName")
        if not company_name:
            return None

        slug = owner.get("slug") or ""
        source_url = f"https://joinrise.co/companies/{slug}" if slug else "https://joinrise.co"

        location_obj = item.get("location") or {}
        location = location_obj.get("address") or "" if isinstance(location_obj, dict) else ""

        return {
            "title": title.strip(),
            "company_name": company_name.strip(),
            "company_id": owner.get("_id") or "",
            "company_slug": slug,
            "source_url": source_url,
            "sector": owner.get("sector") or "",
            "funding": owner.get("funding") or "",
            "team_size": owner.get("teamSize"),
            "company_location": owner.get("location") or "",
            "location": location.strip(),
            "department": item.get("department") or "",
            "work_type": item.get("type") or "",
            "apply_url": item.get("url") or "",
        }

    def _group_by_company(self, jobs: list[dict]) -> dict[str, list[dict]]:
        """Group jobs by company ID (falls back to lowercased name)."""
        grouped: dict[str, list[dict]] = defaultdict(list)
        for job in jobs:
            key = job["company_id"] or job["company_name"].lower()
            grouped[key].append(job)
        return dict(grouped)

    def _create_signal(self, jobs: list[dict]) -> Signal:
        """Create a hiring signal from a company's job listings."""
        first = jobs[0]
        company_name = first["company_name"]

        job_titles = list(dict.fromkeys(j["title"] for j in jobs))[:10]
        locations = list(dict.fromkeys(j["location"] for j in jobs if j["location"]))[:5]
        departments = list(dict.fromkeys(j["department"] for j in jobs if j["department"]))[:5]

        data: dict = {
            "new_jobs_count": len(jobs),
            "job_titles": job_titles,
        }
        if locations:
            data["locations"] = locations
        if departments:
            data["departments"] = departments
        if first["sector"]:
            data["sector"] = first["sector"]
        if first["funding"]:
            data["funding_stage"] = first["funding"]
        if first["team_size"]:
            data["team_size"] = first["team_size"]
        if first["company_location"]:
            data["company_location"] = first["company_location"]

        return Signal(
            company_name=company_name,
            company_domain="",
            category="company_hiring",
            signal_type="hiring",
            source=self.source,
            source_url=first["source_url"],
            title=f"{company_name} is hiring: {len(jobs)} new positions",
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

    parser = argparse.ArgumentParser(description="JoinRise Signal Scraper")
    parser.add_argument(
        "--max-pages", type=int, default=10,
        help="Pages to fetch (50 jobs/page, default: 10)",
    )
    parser.add_argument(
        "--min-jobs", type=int, default=1,
        help="Minimum jobs per company for a signal (default: 1)",
    )
    parser.add_argument(
        "--output", default=None,
        help="Output JSON file (default: stdout)",
    )

    args = parser.parse_args()

    scraper = JoinRiseSignalScraper()
    signals = await scraper.scrape(
        max_pages=args.max_pages,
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
