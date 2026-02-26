"""
Welcome to the Jungle Signal Scraper - Extracts hiring signals via Algolia search API.

WTTJ uses Algolia InstantSearch for their job board. The public client API key
and application ID are embedded in the page's JavaScript bundle (window.env)
and are designed for browser-side read-only use. This scraper calls the same
endpoint the browser calls.

Usage:
    from welcome_to_the_jungle_scraper import WelcomeToTheJungleSignalScraper

    scraper = WelcomeToTheJungleSignalScraper()
    signals = await scraper.scrape(days=7)

    # Returns list of signal dicts ready for upload
    print(f"Found {len(signals)} signals")
"""

import asyncio
import logging
from collections import defaultdict
from datetime import datetime, timedelta, timezone

import httpx

from .models import Signal

logger = logging.getLogger(__name__)

ALGOLIA_APP_ID = "CSEKHVMS53"
ALGOLIA_API_KEY = "4bd8f6215d0cc52b26430765769e65a0"
INDEX_NAME = "wttj_jobs_production_en"
ALGOLIA_URL = (
    f"https://{ALGOLIA_APP_ID.lower()}-dsn.algolia.net"
    f"/1/indexes/{INDEX_NAME}/query"
)

WTTJ_BASE = "https://www.welcometothejungle.com"
HITS_PER_PAGE = 100
MAX_PAGES = 50  # cap: 100 hits × 50 pages = 5,000 jobs per run
REQUEST_DELAY = 0.3  # seconds between pages to be polite


class WelcomeToTheJungleSignalScraper:
    """
    Scraper for WTTJ using the public Algolia search API.

    Fetches English-language jobs posted within the configured time window,
    groups them by company, and returns one hiring signal per company.

    No browser needed — direct Algolia API calls are much faster and more
    reliable than Playwright scrolling on this Algolia InstantSearch page.
    """

    def __init__(self, request_delay: float = REQUEST_DELAY):
        self.request_delay = request_delay
        self.source = "welcometothejungle"

    async def scrape(
        self,
        days: int = 7,
        min_jobs_per_company: int = 1,
    ) -> list[dict]:
        """
        Fetch hiring signals from WTTJ via Algolia API.

        Args:
            days: Only include jobs published within this many days
            min_jobs_per_company: Minimum jobs to create a signal for a company

        Returns:
            List of signal dicts ready for webhook upload
        """
        logger.info("Starting Welcome to the Jungle scraper (Algolia API)")
        cutoff_ts = int(
            (datetime.now(timezone.utc) - timedelta(days=days)).timestamp()
        )

        headers = {
            "x-algolia-api-key": ALGOLIA_API_KEY,
            "x-algolia-application-id": ALGOLIA_APP_ID,
            "content-type": "application/json",
            "referer": f"{WTTJ_BASE}/",
            "origin": WTTJ_BASE,
        }

        company_map: dict[str, dict] = {}
        page = 0
        total_fetched = 0

        async with httpx.AsyncClient(timeout=30.0) as client:
            while page < MAX_PAGES:
                payload = {
                    "query": "",
                    "hitsPerPage": HITS_PER_PAGE,
                    "page": page,
                    "filters": f"language:en AND published_at_timestamp > {cutoff_ts}",
                    "attributesToRetrieve": [
                        "name",
                        "slug",
                        "organization.name",
                        "organization.slug",
                        "remote",
                        "published_at_date",
                        "new_profession.category_name",
                    ],
                }

                try:
                    resp = await client.post(ALGOLIA_URL, headers=headers, json=payload)
                    resp.raise_for_status()
                except httpx.HTTPError as e:
                    logger.warning(f"Algolia request failed on page {page}: {e}")
                    break

                data = resp.json()
                hits = data["hits"]
                nb_pages = data["nbPages"]

                if not hits:
                    logger.debug(f"No hits on page {page}, stopping")
                    break

                for hit in hits:
                    org = hit.get("organization") or {}
                    org_slug = org.get("slug") or ""
                    org_name = org.get("name") or ""
                    if not org_slug or not org_name:
                        continue

                    job_title = hit.get("name") or ""
                    job_slug = hit.get("slug") or ""
                    remote = hit.get("remote") or ""
                    category = (
                        (hit.get("new_profession") or {}).get("category_name") or ""
                    )

                    job_url = f"{WTTJ_BASE}/en/companies/{org_slug}/jobs/{job_slug}"
                    company_url = f"{WTTJ_BASE}/en/companies/{org_slug}"

                    if org_slug not in company_map:
                        company_map[org_slug] = {
                            "company_name": org_name,
                            "company_url": company_url,
                            "jobs": [],
                        }

                    company_map[org_slug]["jobs"].append(
                        {
                            "title": job_title,
                            "url": job_url,
                            "remote": remote,
                            "category": category,
                        }
                    )

                total_fetched += len(hits)
                logger.info(
                    f"Page {page + 1}/{min(nb_pages, MAX_PAGES)}: "
                    f"{len(hits)} hits, {len(company_map)} companies so far"
                )

                page += 1
                if page >= nb_pages or page >= MAX_PAGES:
                    break

                await asyncio.sleep(self.request_delay)

        logger.info(f"Fetched {total_fetched} jobs from {len(company_map)} companies")

        signals = []
        for company_data in sorted(
            company_map.values(), key=lambda c: len(c["jobs"]), reverse=True
        ):
            if len(company_data["jobs"]) < min_jobs_per_company:
                continue
            signal = self._create_hiring_signal(company_data)
            signals.append(signal.to_dict())
            logger.debug(
                f"  {company_data['company_name']}: {len(company_data['jobs'])} jobs"
            )

        logger.info(f"Scraping complete. Found {len(signals)} signals.")
        return signals

    def _create_hiring_signal(self, company: dict) -> Signal:
        """Create a hiring signal from grouped company job data."""
        jobs = company["jobs"]
        job_count = len(jobs)

        job_titles = list(dict.fromkeys(j["title"] for j in jobs if j["title"]))[:10]

        remote_counts: dict[str, int] = defaultdict(int)
        for job in jobs:
            if job["remote"]:
                remote_counts[job["remote"]] += 1

        categories = list(
            dict.fromkeys(j["category"] for j in jobs if j["category"])
        )[:5]

        data: dict = {
            "new_jobs_count": job_count,
            "job_titles": job_titles,
            "wttj_company_url": company["company_url"],
        }
        if remote_counts:
            data["remote_breakdown"] = dict(remote_counts)
        if categories:
            data["categories"] = categories

        title = f"{company['company_name']} is hiring: {job_count} new positions"

        return Signal(
            company_name=company["company_name"],
            company_domain="",
            category="company_hiring",
            signal_type="hiring",
            source=self.source,
            source_url=company["company_url"],
            title=title,
            signal_date=datetime.now(timezone.utc).strftime("%Y-%m-%d"),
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
        "--days",
        type=int,
        default=7,
        help="Number of days to look back (default: 7)",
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

    args = parser.parse_args()

    scraper = WelcomeToTheJungleSignalScraper()
    signals = await scraper.scrape(
        days=args.days,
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
