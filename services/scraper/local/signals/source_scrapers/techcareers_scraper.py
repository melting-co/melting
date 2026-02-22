"""
TechCareers Signal Scraper - Extracts hiring signals from techcareers.com.

This scraper:
1. Fetches SSR-rendered public job search pages (no browser, no auth required)
2. Extracts bydConstants.JobSearchJobModels embedded JSON from the HTML
3. Groups jobs by company and returns structured hiring signals

Key API findings:
- Endpoint: GET https://www.techcareers.com/js/form/searchform.asp
- Required params: k={keyword}&pg={page}
- 20 jobs per page; ~18,700 total jobs across all keywords
- Job data in bydConstants.JobSearchJobModels: Company, Title, Location, Age, ViewJobUrl
- No authentication required — pages are public SSR

Strategy: sweep across keyword search pages to collect unique companies.
Each keyword+page combination returns up to 20 distinct job listings.

Usage:
    from techcareers_scraper import TechCareersSignalScraper

    scraper = TechCareersSignalScraper()
    signals = await scraper.scrape()

    print(f"Found {len(signals)} signals")
"""

import asyncio
import json
import logging
from collections import defaultdict
from datetime import datetime
from typing import Optional

import httpx

from .models import Signal

logger = logging.getLogger(__name__)

SEARCH_URL = "https://www.techcareers.com/js/form/searchform.asp"

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/130.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9",
    "Referer": "https://www.techcareers.com/",
}

# Job search keywords — each returns up to 20 unique companies per page.
# Covers tech, data, product, design, and business roles.
SEARCH_KEYWORDS = [
    "software engineer",
    "data scientist",
    "product manager",
    "data analyst",
    "machine learning engineer",
    "frontend developer",
    "backend engineer",
    "devops engineer",
    "cloud engineer",
    "security engineer",
    "mobile developer",
    "full stack developer",
    "data engineer",
    "ux designer",
    "marketing manager",
    "sales engineer",
    "finance analyst",
    "operations manager",
]

_BYD_CONSTANTS_MARKER = "var bydConstants = window.bydConstants = "


class TechCareersSignalScraper:
    """
    Scraper for extracting hiring signals from techcareers.com public SSR pages.

    Fetches job keyword search pages with httpx, extracts bydConstants JSON
    embedded in HTML, and groups jobs by company to emit one hiring signal per company.
    """

    def __init__(self, request_delay: float = 0.5):
        """
        Args:
            request_delay: Seconds between page requests
        """
        self.request_delay = request_delay
        self.source = "techcareers"

    async def scrape(
        self,
        keywords: Optional[list[str]] = None,
        pages_per_keyword: int = 2,
        min_jobs_per_company: int = 1,
    ) -> list[dict]:
        """
        Scrape techcareers.com for hiring signals.

        Args:
            keywords: Search keywords to use (None = all default keywords)
            pages_per_keyword: Pages per keyword (20 jobs/page, default 2 = 40/keyword)
            min_jobs_per_company: Minimum jobs to emit a signal for a company

        Returns:
            List of signal dicts ready for webhook upload
        """
        target_keywords = keywords or SEARCH_KEYWORDS
        logger.info(
            f"Starting techcareers.com scraper "
            f"({len(target_keywords)} keywords × {pages_per_keyword} pages)"
        )

        all_jobs = await self._fetch_all_jobs(target_keywords, pages_per_keyword)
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

    async def _fetch_all_jobs(
        self,
        keywords: list[str],
        pages_per_keyword: int,
    ) -> list[dict]:
        """Fetch all keyword×page combinations and collect job records."""
        all_jobs: list[dict] = []
        seen_job_ids: set[str] = set()
        total = len(keywords) * pages_per_keyword

        async with httpx.AsyncClient(
            headers=HEADERS, timeout=20.0, follow_redirects=True
        ) as client:
            count = 0
            for keyword in keywords:
                for page in range(1, pages_per_keyword + 1):
                    count += 1
                    logger.info(f"[{count}/{total}] keyword='{keyword}' page={page}")

                    jobs = await self._fetch_page(client, keyword, page, seen_job_ids)
                    all_jobs.extend(jobs)
                    logger.info(f"  → {len(jobs)} new jobs (total: {len(all_jobs)})")

                    if count < total:
                        await asyncio.sleep(self.request_delay)

        return all_jobs

    async def _fetch_page(
        self,
        client: httpx.AsyncClient,
        keyword: str,
        page: int,
        seen_job_ids: set[str],
    ) -> list[dict]:
        """Fetch one keyword+page and parse job records."""
        params = {"k": keyword, "pg": page}
        try:
            response = await client.get(SEARCH_URL, params=params)
            response.raise_for_status()
        except httpx.HTTPStatusError as e:
            logger.warning(
                f"HTTP {e.response.status_code} for '{keyword}' pg={page}, skipping"
            )
            return []
        except Exception as e:
            logger.warning(f"Request error for '{keyword}' pg={page}: {e}, skipping")
            return []

        job_models = self._extract_job_models(response.text, keyword, page)
        if job_models is None:
            return []

        jobs = []
        for job_id, item in job_models.items():
            if job_id in seen_job_ids:
                continue
            seen_job_ids.add(job_id)

            parsed = self._parse_job(item, job_id)
            if parsed:
                jobs.append(parsed)

        return jobs

    def _extract_job_models(
        self, html: str, keyword: str, page: int
    ) -> Optional[dict]:
        """Extract JobSearchJobModels from bydConstants embedded in HTML."""
        idx = html.find(_BYD_CONSTANTS_MARKER)
        if idx == -1:
            logger.warning(f"No bydConstants found for '{keyword}' pg={page}")
            return None

        start = idx + len(_BYD_CONSTANTS_MARKER)

        # Walk the HTML to find the matching closing brace for the JSON object
        depth = 0
        end = start
        for i, ch in enumerate(html[start:], start):
            if ch == "{":
                depth += 1
            elif ch == "}":
                depth -= 1
                if depth == 0:
                    end = i + 1
                    break

        try:
            data = json.loads(html[start:end])
        except json.JSONDecodeError as e:
            logger.warning(f"JSON parse error for '{keyword}' pg={page}: {e}")
            return None

        job_models = data.get("JobSearchJobModels")
        if not job_models:
            logger.warning(f"No JobSearchJobModels for '{keyword}' pg={page}")
            return None

        return job_models

    def _parse_job(self, item: dict, job_id: str) -> Optional[dict]:
        """
        Parse one techcareers.com job entry into a normalized dict.

        Field paths (from API inspection):
          company_name → item["Company"]
          title        → item["Title"]
          location     → item["Location"]
          age          → item["Age"]
          source_url   → item["ViewJobUrl"]
        """
        company_name = item.get("Company")
        if not company_name:
            return None

        title = item.get("Title")
        if not title:
            return None

        view_url = item.get("ViewJobUrl") or ""
        if view_url and not view_url.startswith("http"):
            source_url = f"https://www.techcareers.com{view_url}"
        else:
            source_url = view_url or "https://www.techcareers.com/jobs"

        return {
            "job_id": job_id,
            "company_name": company_name.strip(),
            "title": title.strip(),
            "location": (item.get("Location") or "").strip(),
            "age": item.get("Age") or "",
            "source_url": source_url,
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

        job_titles = list(dict.fromkeys(j["title"] for j in jobs))[:10]
        locations = list(
            dict.fromkeys(j["location"] for j in jobs if j["location"])
        )[:5]

        data: dict = {
            "new_jobs_count": len(jobs),
            "job_titles": job_titles,
        }
        if locations:
            data["locations"] = locations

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

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s - %(levelname)s - %(message)s",
    )

    parser = argparse.ArgumentParser(description="TechCareers Signal Scraper")
    parser.add_argument(
        "--keywords",
        nargs="+",
        default=None,
        help="Search keywords to use (default: all built-in keywords)",
    )
    parser.add_argument(
        "--pages",
        type=int,
        default=2,
        help="Pages per keyword (20 jobs/page, default: 2)",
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

    scraper = TechCareersSignalScraper()
    signals = await scraper.scrape(
        keywords=args.keywords,
        pages_per_keyword=args.pages,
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
