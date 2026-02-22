"""
Jobright Signal Scraper - Extracts hiring signals from jobright.ai.

This scraper:
1. Fetches SSR-rendered public job listing pages (no browser, no auth required)
2. Extracts __NEXT_DATA__ JSON embedded in the HTML for each job category
3. Groups jobs by company and returns structured hiring signals

Key API findings:
- Endpoint: GET https://jobright.ai/job-list/{category-slug}
- Data source: __NEXT_DATA__ embedded JSON in SSR HTML
- Each category page returns 20 jobs with full companyResult data
- No authentication required — pages are public SSR
- Company data includes: name, URL, size, location, categories, funding stage

Strategy: sweep across N job category slugs to collect unique companies.
Each category returns a different set of 20 companies.

Usage:
    from jobright_scraper import JobrightSignalScraper

    scraper = JobrightSignalScraper()
    signals = await scraper.scrape()

    print(f"Found {len(signals)} signals")
"""

import asyncio
import logging
import re
import json
from collections import defaultdict
from datetime import datetime
from typing import Optional
from urllib.parse import urlparse

import httpx

from .models import Signal

logger = logging.getLogger(__name__)

BASE_URL = "https://jobright.ai/job-list"

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/130.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9",
}

# Job category slugs — each returns a distinct set of 20 companies.
# Covers tech, finance, operations, design, and marketing roles.
JOB_CATEGORY_SLUGS = [
    "software-engineer-jobs",
    "data-scientist-jobs",
    "product-manager-jobs",
    "data-analyst-jobs",
    "machine-learning-engineer-jobs",
    "frontend-engineer-jobs",
    "backend-engineer-jobs",
    "devops-engineer-jobs",
    "cloud-engineer-jobs",
    "cybersecurity-jobs",
    "mobile-developer-jobs",
    "ai-engineer-jobs",
    "full-stack-developer-jobs",
    "data-engineer-jobs",
    "business-analyst-jobs",
    "ux-designer-jobs",
    "marketing-manager-jobs",
    "sales-manager-jobs",
    "finance-analyst-jobs",
    "operations-manager-jobs",
    "account-executive-jobs",
    "software-architect-jobs",
    "site-reliability-engineer-jobs",
    "research-scientist-jobs",
]

_NEXT_DATA_RE = re.compile(
    r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>',
    re.DOTALL,
)


class JobrightSignalScraper:
    """
    Scraper for extracting hiring signals from jobright.ai public SSR pages.

    Fetches job category listing pages with httpx, extracts __NEXT_DATA__,
    and groups jobs by company to emit one hiring signal per company.
    """

    def __init__(self, request_delay: float = 0.5):
        """
        Args:
            request_delay: Seconds between page requests (be polite)
        """
        self.request_delay = request_delay
        self.source = "jobright"

    async def scrape(
        self,
        slugs: Optional[list[str]] = None,
        min_jobs_per_company: int = 1,
    ) -> list[dict]:
        """
        Scrape jobright.ai for hiring signals.

        Args:
            slugs: Job category slugs to fetch (None = all default slugs)
            min_jobs_per_company: Minimum jobs to emit a signal for a company

        Returns:
            List of signal dicts ready for webhook upload
        """
        target_slugs = slugs or JOB_CATEGORY_SLUGS
        logger.info(f"Starting jobright.ai scraper ({len(target_slugs)} categories)")

        all_jobs = await self._fetch_all_categories(target_slugs)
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

    async def _fetch_all_categories(self, slugs: list[str]) -> list[dict]:
        """Fetch all job category pages and collect job records."""
        all_jobs: list[dict] = []
        seen_job_ids: set[str] = set()

        async with httpx.AsyncClient(headers=HEADERS, timeout=20.0, follow_redirects=True) as client:
            for i, slug in enumerate(slugs):
                jobs = await self._fetch_category(client, slug, seen_job_ids)
                all_jobs.extend(jobs)
                logger.info(f"  [{i+1}/{len(slugs)}] {slug}: {len(jobs)} jobs (total: {len(all_jobs)})")

                if i < len(slugs) - 1:
                    await asyncio.sleep(self.request_delay)

        return all_jobs

    async def _fetch_category(
        self,
        client: httpx.AsyncClient,
        slug: str,
        seen_job_ids: set[str],
    ) -> list[dict]:
        """Fetch one job category page and parse its jobs."""
        url = f"{BASE_URL}/{slug}"
        try:
            response = await client.get(url)
            response.raise_for_status()
        except httpx.HTTPStatusError as e:
            logger.warning(f"HTTP {e.response.status_code} for {slug}, skipping")
            return []
        except Exception as e:
            logger.warning(f"Request error for {slug}: {e}, skipping")
            return []

        page_props = self._extract_page_props(response.text, slug)
        if page_props is None:
            return []

        raw_jobs = page_props.get("jobList") or []
        jobs = []
        for item in raw_jobs:
            job_id = (item.get("jobResult") or {}).get("jobId")
            if job_id and job_id in seen_job_ids:
                continue
            if job_id:
                seen_job_ids.add(job_id)

            parsed = self._parse_job(item, slug)
            if parsed:
                jobs.append(parsed)

        return jobs

    def _extract_page_props(self, html: str, slug: str) -> Optional[dict]:
        """Extract pageProps from __NEXT_DATA__ script tag."""
        match = _NEXT_DATA_RE.search(html)
        if not match:
            logger.warning(f"No __NEXT_DATA__ found for {slug}")
            return None

        try:
            data = json.loads(match.group(1))
        except json.JSONDecodeError as e:
            logger.warning(f"JSON parse error for {slug}: {e}")
            return None

        props = data.get("props")
        if not props:
            logger.warning(f"No 'props' in __NEXT_DATA__ for {slug}")
            return None
        return props.get("pageProps")

    def _parse_job(self, item: dict, source_slug: str) -> Optional[dict]:
        """
        Parse one jobright.ai job listing item into a normalized dict.

        Field paths (from API inspection):
          title        → item["jobResult"]["jobTitle"]
          location     → item["jobResult"]["jobLocation"]
          company_name → item["companyResult"]["companyName"]
          company_url  → item["companyResult"]["companyURL"]
          company_size → item["companyResult"]["companySize"]
          categories   → item["companyResult"]["companyCategories"]
          funding      → item["companyResult"]["fundraisingCurrentStage"]
        """
        job_result = item.get("jobResult")
        company_result = item.get("companyResult")

        if not job_result or not company_result:
            return None

        title = job_result.get("jobTitle")
        company_name = company_result.get("companyName")
        if not title or not company_name:
            return None

        company_url = company_result.get("companyURL") or ""
        company_domain = _extract_domain(company_url) if company_url else ""
        location = job_result.get("jobLocation") or ""
        apply_url = job_result.get("applyLink") or job_result.get("url") or ""

        return {
            "title": title.strip(),
            "company_name": company_name.strip(),
            "company_domain": company_domain,
            "company_url": company_url,
            "company_size": company_result.get("companySize") or "",
            "company_categories": company_result.get("companyCategories") or "",
            "company_location": company_result.get("companyLocation") or "",
            "funding_stage": company_result.get("fundraisingCurrentStage") or "",
            "funding_total": company_result.get("fundraisingTotalFunding") or "",
            "location": location.strip(),
            "apply_url": apply_url,
            "source_slug": source_slug,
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

        source_url = first["company_url"] or first["apply_url"] or "https://jobright.ai"

        data: dict = {
            "new_jobs_count": len(jobs),
            "job_titles": job_titles,
        }
        if locations:
            data["locations"] = locations
        if company_domain:
            data["company_domain"] = company_domain
        if first["company_size"]:
            data["company_size"] = first["company_size"]
        if first["company_categories"]:
            data["company_categories"] = first["company_categories"]
        if first["funding_stage"]:
            data["funding_stage"] = first["funding_stage"]
        if first["funding_total"]:
            data["funding_total"] = first["funding_total"]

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
        return parsed.netloc.removeprefix("www.")
    except Exception:
        return url


async def main():
    """Run the scraper as a standalone script."""
    import argparse

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s - %(levelname)s - %(message)s",
    )

    parser = argparse.ArgumentParser(description="Jobright Signal Scraper")
    parser.add_argument(
        "--slugs",
        nargs="+",
        default=None,
        help="Job category slugs to scrape (default: all built-in slugs)",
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

    scraper = JobrightSignalScraper()
    signals = await scraper.scrape(
        slugs=args.slugs,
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
