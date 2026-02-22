"""
Hiring Cafe Signal Scraper - Extracts hiring signals from hiring.cafe.

This scraper:
1. Calls the hiring.cafe search API via GET (no browser needed — fast)
2. Paginates using ?size=1000&page=N, each page returns ~4000 results
3. Groups jobs by company name and returns structured hiring signals

Key API findings:
- Endpoint: GET https://hiring.cafe/api/search-jobs?size=1000&page=N
- Response: {"results": [...]}
- Job title: item["job_information"]["title"]
- Company: item["v5_processed_job_data"]["company_name"]
- Domain:  item["v5_processed_job_data"]["company_website"] (nullable)
- Location: item["v5_processed_job_data"]["formatted_workplace_location"]

Usage:
    from hiring_cafe_scraper import HiringCafeSignalScraper

    scraper = HiringCafeSignalScraper()
    signals = await scraper.scrape()

    print(f"Found {len(signals)} signals")
"""

import asyncio
import logging
from collections import defaultdict
from datetime import datetime
from typing import Optional
from urllib.parse import urlparse

import httpx

from .models import Signal

logger = logging.getLogger(__name__)

API_URL = "https://hiring.cafe/api/search-jobs"

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/130.0.0.0 Safari/537.36"
    ),
    "Accept": "application/json, text/plain, */*",
    "Referer": "https://hiring.cafe/",
    "Origin": "https://hiring.cafe",
    "Accept-Language": "en-US,en;q=0.9",
}


class HiringCafeSignalScraper:
    """
    Scraper for extracting hiring signals from hiring.cafe's search API.

    Uses GET /api/search-jobs?size=1000&page=N with httpx (no Playwright).
    Groups job listings by company and emits one hiring signal per company.
    """

    def __init__(self, request_delay: float = 1.0):
        """
        Args:
            request_delay: Seconds between paginated API requests
        """
        self.request_delay = request_delay
        self.source = "hiring_cafe"

    async def scrape(
        self,
        max_pages: int = 3,
        min_jobs_per_company: int = 1,
    ) -> list[dict]:
        """
        Scrape hiring.cafe for hiring signals.

        Args:
            max_pages: Pages to fetch (each yields ~4000 jobs with size=1000)
            min_jobs_per_company: Minimum jobs to emit a signal for a company

        Returns:
            List of signal dicts ready for webhook upload
        """
        logger.info(f"Starting hiring.cafe scraper (max_pages={max_pages})")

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
        """Paginate through the hiring.cafe API and collect all job records."""
        all_jobs: list[dict] = []
        seen_ids: set[str] = set()

        async with httpx.AsyncClient(headers=HEADERS, timeout=30.0, follow_redirects=True) as client:
            for page in range(max_pages):
                params = {"size": 1000, "page": page}
                logger.info(f"Fetching page {page + 1}/{max_pages} (size=1000)")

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

                raw = data["results"]
                if not raw:
                    logger.info(f"Empty page {page}, stopping pagination")
                    break

                new_jobs = 0
                for item in raw:
                    job_id = item.get("id") or item.get("objectID")
                    if job_id and job_id in seen_ids:
                        continue
                    if job_id:
                        seen_ids.add(job_id)

                    parsed = self._parse_job(item)
                    if parsed:
                        all_jobs.append(parsed)
                        new_jobs += 1

                logger.info(f"  Page {page + 1}: {new_jobs} new jobs (total: {len(all_jobs)})")

                if new_jobs == 0:
                    logger.info("No new jobs on this page, stopping")
                    break

                if page < max_pages - 1:
                    await asyncio.sleep(self.request_delay)

        return all_jobs

    def _parse_job(self, item: dict) -> Optional[dict]:
        """
        Parse a single hiring.cafe job record into a normalized dict.

        Field paths (from API inspection):
          title    → item["job_information"]["title"]
          company  → item["v5_processed_job_data"]["company_name"]
          domain   → item["v5_processed_job_data"]["company_website"]
          location → item["v5_processed_job_data"]["formatted_workplace_location"]
        """
        job_info = item.get("job_information")
        v5 = item.get("v5_processed_job_data")

        title = job_info["title"] if job_info else None
        if not title:
            return None

        company_name = v5["company_name"] if v5 else None
        if not company_name:
            return None

        company_website = v5["company_website"] if v5 else None
        company_domain = _extract_domain(company_website) if company_website else ""
        location = v5["formatted_workplace_location"] if v5 else None
        apply_url = item.get("apply_url") or ""

        return {
            "title": title.strip(),
            "company_name": company_name.strip(),
            "company_domain": company_domain,
            "location": location.strip() if location else "",
            "apply_url": apply_url,
        }

    def _group_by_company(self, jobs: list[dict]) -> dict[str, list[dict]]:
        """Group jobs by company name (lowercased for dedup)."""
        grouped: dict[str, list[dict]] = defaultdict(list)
        for job in jobs:
            key = job["company_name"].lower()
            grouped[key].append(job)
        return dict(grouped)

    def _create_signal(self, jobs: list[dict]) -> Signal:
        """Create a hiring signal from a company's job listings."""
        first = jobs[0]
        company_name = first["company_name"]
        company_domain = first["company_domain"]

        job_titles = list(dict.fromkeys(j["title"] for j in jobs))[:10]
        locations = list(dict.fromkeys(j["location"] for j in jobs if j["location"]))[:5]

        source_url = first["apply_url"] or "https://hiring.cafe"

        data: dict = {
            "new_jobs_count": len(jobs),
            "job_titles": job_titles,
        }
        if locations:
            data["locations"] = locations
        if company_domain:
            data["company_domain"] = company_domain

        return Signal(
            company_name=company_name,
            company_domain=company_domain,
            category="company_hiring",
            signal_type="hiring",
            source=self.source,
            source_url=source_url,
            title=f"{company_name} is hiring: {len(jobs)} new positions",
            signal_date=datetime.now().strftime("%Y-%m-%d"),
            data=data,
        )


def _extract_domain(url: str) -> str:
    """Extract bare domain from a URL string."""
    try:
        parsed = urlparse(url if "://" in url else f"https://{url}")
        netloc = parsed.netloc
        return netloc.removeprefix("www.") or url
    except Exception:
        return url


async def main():
    """Run the scraper as a standalone script."""
    import argparse
    import json

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s - %(levelname)s - %(message)s",
    )

    parser = argparse.ArgumentParser(description="Hiring Cafe Signal Scraper")
    parser.add_argument(
        "--max-pages",
        type=int,
        default=1,
        help="Pages to fetch (each ~4000 jobs, default: 1)",
    )
    parser.add_argument(
        "--min-jobs",
        type=int,
        default=1,
        help="Minimum jobs per company for a signal (default: 1)",
    )
    parser.add_argument(
        "--output",
        default=None,
        help="Output JSON file (default: stdout)",
    )

    args = parser.parse_args()

    scraper = HiringCafeSignalScraper()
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
