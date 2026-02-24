"""
NoDesk Signal Scraper - Extracts remote hiring signals from nodesk.co.

This scraper:
1. Queries nodesk.co's public Algolia index (no auth beyond Referer header)
2. Groups jobs by company and filters to companies with recent postings
3. Returns one hiring signal per company with job titles, salary, and location

Key API findings:
- Algolia app ID: 0586L1SOK8
- Algolia API key: 8dacb58c6f375cba28e19ecf1f03e9e1 (public, Referer-restricted)
- Index: jobPosts; hitsPerPage max: 90; ~489 total jobs across ~6 pages
- Job fields: title, company.name, permalink, datePublished, baseSalary,
  applicantLocations, applicantLocationRegions, role.name, employmentTypes, keywords

Deduplication: source_url embeds a hash of the company's sorted job titles.
Same job set → same hash → DB ON CONFLICT blocks re-insert.
Changed job set → new hash → new signal inserted.

Usage:
    from local.signals.source_scrapers.nodesk_scraper import NoDeskSignalScraper

    scraper = NoDeskSignalScraper()
    signals = await scraper.scrape(days=7)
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

BASE_URL = "https://nodesk.co"
ALGOLIA_URL = "https://0586L1SOK8-dsn.algolia.net/1/indexes/jobPosts/query"
HITS_PER_PAGE = 90

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/130.0.0.0 Safari/537.36"
    ),
    "X-Algolia-Application-Id": "0586L1SOK8",
    "X-Algolia-API-Key": "8dacb58c6f375cba28e19ecf1f03e9e1",
    "Content-Type": "application/json",
    "Referer": "https://nodesk.co/",
}


class NoDeskSignalScraper:
    """
    Scraper for extracting remote hiring signals from nodesk.co via Algolia.

    Queries the public Algolia jobPosts index, groups jobs by company, and emits
    one hiring signal per company that has posted within the requested window.
    Deduplication is DB-native via a hash of each company's current job titles.
    """

    def __init__(self, request_delay: float = 0.5):
        """
        Args:
            request_delay: Seconds between Algolia page requests
        """
        self.request_delay = request_delay
        self.source = "nodesk"

    async def scrape(
        self,
        days: int = 7,
        min_jobs_per_company: int = 1,
    ) -> list[dict]:
        """
        Scrape nodesk.co for remote hiring signals.

        Args:
            days: Only include companies with at least one job posted within this
                  many days. 0 = include all regardless of age.
            min_jobs_per_company: Minimum jobs per company to emit a signal.

        Returns:
            List of signal dicts ready for webhook upload.
        """
        logger.info(f"Starting NoDesk scraper (days={days})")

        all_jobs = await self._fetch_all_jobs()
        logger.info(f"Fetched {len(all_jobs)} total job listings")

        companies = self._group_by_company(all_jobs)
        logger.info(f"Found {len(companies)} unique companies")

        cutoff = (
            datetime.now(timezone.utc) - timedelta(days=days) if days > 0 else None
        )

        signals = []
        for jobs in companies.values():
            if len(jobs) < min_jobs_per_company:
                continue

            if cutoff:
                has_recent = any(
                    j["date_published"] and j["date_published"] >= cutoff
                    for j in jobs
                )
                if not has_recent:
                    continue

            signal = self._create_signal(jobs)
            signals.append(signal.to_dict())
            logger.debug(f"  Signal: {jobs[0]['company_name']} ({len(jobs)} jobs)")

        logger.info(f"Scraping complete. Found {len(signals)} signals.")
        return signals

    async def _fetch_all_jobs(self) -> list[dict]:
        """Paginate through the Algolia jobPosts index and return all job records."""
        all_jobs: list[dict] = []
        seen_ids: set[str] = set()

        async with httpx.AsyncClient(headers=HEADERS, timeout=20.0) as client:
            page = 0
            while True:
                logger.info(f"Fetching Algolia page {page}")
                try:
                    response = await client.post(
                        ALGOLIA_URL,
                        json={"query": "", "hitsPerPage": HITS_PER_PAGE, "page": page},
                    )
                    response.raise_for_status()
                    data = response.json()
                except httpx.HTTPStatusError as e:
                    logger.warning(
                        f"HTTP {e.response.status_code} on page {page}, stopping"
                    )
                    break
                except Exception as e:
                    logger.warning(f"Request error on page {page}: {e}, stopping")
                    break

                hits = data.get("hits") or []
                nb_pages = data["nbPages"]

                if not hits:
                    break

                new_count = 0
                for hit in hits:
                    obj_id = hit.get("objectID")
                    if obj_id and obj_id in seen_ids:
                        continue
                    if obj_id:
                        seen_ids.add(obj_id)
                    parsed = self._parse_hit(hit)
                    if parsed:
                        all_jobs.append(parsed)
                        new_count += 1

                logger.info(f"  Page {page}: {new_count} jobs (total: {len(all_jobs)})")

                page += 1
                if page >= nb_pages:
                    break

                await asyncio.sleep(self.request_delay)

        return all_jobs

    def _parse_hit(self, hit: dict) -> Optional[dict]:
        """Parse one Algolia hit into a normalized job dict."""
        title = hit.get("title")
        if not title:
            return None

        company = hit.get("company") or {}
        company_name = company.get("name")
        if not company_name:
            return None

        permalink = hit.get("permalink") or ""
        source_url = f"{BASE_URL}{permalink}" if permalink else BASE_URL

        date_published: Optional[datetime] = None
        raw_date = hit.get("datePublished")
        if raw_date:
            date_published = datetime.fromisoformat(raw_date).replace(
                tzinfo=timezone.utc
            )

        locations = [
            loc["name"]
            for loc in (hit.get("applicantLocations") or [])
            if loc.get("name")
        ]
        region_tags = hit.get("applicantLocationRegions") or []
        role = (hit.get("role") or {}).get("name") or ""
        employment_types = [
            et["name"]
            for et in (hit.get("employmentTypes") or [])
            if et.get("name")
        ]
        keywords = [
            kw["name"]
            for kw in (hit.get("keywords") or [])
            if kw.get("name")
        ]

        return {
            "title": title.strip(),
            "company_name": company_name.strip(),
            "source_url": source_url,
            "date_published": date_published,
            "salary": hit.get("baseSalary") or "",
            "locations": locations,
            "region_tags": region_tags,
            "role": role,
            "employment_types": employment_types,
            "keywords": keywords,
        }

    def _group_by_company(self, jobs: list[dict]) -> dict[str, list[dict]]:
        """Group jobs by lowercased company name."""
        grouped: dict[str, list[dict]] = defaultdict(list)
        for job in jobs:
            key = job["company_name"].lower()
            grouped[key].append(job)
        return dict(grouped)

    def _job_set_hash(self, jobs: list[dict]) -> str:
        """Hash sorted job titles to detect when a company's job set changes."""
        content = "|".join(sorted(j["title"] for j in jobs))
        return hashlib.sha256(content.encode()).hexdigest()[:12]

    def _create_signal(self, jobs: list[dict]) -> Signal:
        """Create one hiring signal from a company's job listings."""
        first = jobs[0]
        company_name = first["company_name"]

        dates = [j["date_published"] for j in jobs if j["date_published"]]
        most_recent = max(dates) if dates else datetime.now(timezone.utc)
        signal_date = most_recent.strftime("%Y-%m-%d")

        job_titles = list(dict.fromkeys(j["title"] for j in jobs))[:10]

        all_regions = list(
            dict.fromkeys(r for j in jobs for r in j["region_tags"])
        )[:5]
        all_roles = list(
            dict.fromkeys(j["role"] for j in jobs if j["role"])
        )[:5]
        all_salaries = list(
            dict.fromkeys(j["salary"] for j in jobs if j["salary"])
        )[:5]
        all_emp_types = list(
            dict.fromkeys(et for j in jobs for et in j["employment_types"])
        )[:3]
        all_keywords = list(
            dict.fromkeys(kw for j in jobs for kw in j["keywords"])
        )[:10]

        data: dict = {
            "job_count": len(jobs),
            "job_titles": job_titles,
        }
        if all_regions:
            data["regions"] = all_regions
        if all_roles:
            data["roles"] = all_roles
        if all_salaries:
            data["salary_ranges"] = all_salaries
        if all_emp_types:
            data["employment_types"] = all_emp_types
        if all_keywords:
            data["keywords"] = all_keywords

        job_hash = self._job_set_hash(jobs)
        company_slug = (
            company_name.lower()
            .replace(" ", "-")
            .replace(",", "")
            .replace(".", "")
        )
        source_url = f"{BASE_URL}/remote-jobs/#{company_slug}-{job_hash}"

        position_word = "position" if len(jobs) == 1 else "positions"
        title = f"{company_name} is hiring: {len(jobs)} remote {position_word} on NoDesk"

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

    parser = argparse.ArgumentParser(description="NoDesk Signal Scraper")
    parser.add_argument(
        "--days",
        type=int,
        default=7,
        help="Include companies with jobs posted within N days (0 = all, default: 7)",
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

    scraper = NoDeskSignalScraper()
    signals = await scraper.scrape(
        days=args.days,
        min_jobs_per_company=args.min_jobs,
    )

    output = json.dumps(signals, indent=2, default=str)

    if args.output:
        with open(args.output, "w") as f:
            f.write(output)
        print(f"Wrote {len(signals)} signals to {args.output}")
    else:
        print(output)


if __name__ == "__main__":
    asyncio.run(main())
