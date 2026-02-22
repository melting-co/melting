"""
Authentic Jobs Signal Scraper - Extracts hiring signals from authenticjobs.com.

This scraper:
1. Fetches the public WP Job Manager RSS feed (no auth required)
2. Parses job title, company, location, and type from each <item>
3. Groups jobs by company and returns structured hiring signals

Key findings:
- Endpoint: GET https://authenticjobs.com/?feed=job_feed&posts_per_page=100
- Single request returns all active listings (currently ~25)
- Custom namespace xmlns:job_listing="https://authenticjobs.com" provides:
    <job_listing:company>  — company name
    <job_listing:location> — location
    <job_listing:job_type> — job type (Full-time, Contract, etc.)
- pubDate in RFC 2822 format
- No authentication required

Usage:
    from authenticjobs_scraper import AuthenticJobsSignalScraper

    scraper = AuthenticJobsSignalScraper()
    signals = await scraper.scrape()

    print(f"Found {len(signals)} signals")
"""

import logging
from collections import defaultdict
from datetime import datetime
from email.utils import parsedate_to_datetime
from typing import Optional
from xml.etree import ElementTree

import httpx

from .models import Signal

logger = logging.getLogger(__name__)

RSS_URL = "https://authenticjobs.com/?feed=job_feed&posts_per_page=100"

# WP Job Manager RSS namespace used for company/location/type fields
JOB_NS = "https://authenticjobs.com"

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/130.0.0.0 Safari/537.36"
    ),
    "Accept": "application/rss+xml, application/xml, text/xml, */*",
}


class AuthenticJobsSignalScraper:
    """
    Scraper for extracting hiring signals from authenticjobs.com RSS feed.

    Fetches the WP Job Manager RSS feed with httpx, parses job listings
    using the job_listing XML namespace, and groups jobs by company
    to emit one hiring signal per company.
    """

    def __init__(self):
        self.source = "authenticjobs"

    async def scrape(self, min_jobs_per_company: int = 1) -> list[dict]:
        """
        Scrape authenticjobs.com for hiring signals.

        Args:
            min_jobs_per_company: Minimum jobs to emit a signal for a company

        Returns:
            List of signal dicts ready for webhook upload
        """
        logger.info("Starting authenticjobs.com scraper")

        jobs = await self._fetch_jobs()
        logger.info(f"Fetched {len(jobs)} job listings")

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

    async def _fetch_jobs(self) -> list[dict]:
        """Fetch the RSS feed and return parsed job records."""
        async with httpx.AsyncClient(
            headers=HEADERS, timeout=20.0, follow_redirects=True
        ) as client:
            try:
                response = await client.get(RSS_URL)
                response.raise_for_status()
            except httpx.HTTPStatusError as e:
                logger.warning(f"HTTP {e.response.status_code} fetching RSS feed")
                return []
            except Exception as e:
                logger.warning(f"Request error fetching RSS feed: {e}")
                return []

        return self._parse_rss(response.text)

    def _parse_rss(self, xml_text: str) -> list[dict]:
        """Parse the WP Job Manager RSS XML and return job dicts."""
        try:
            root = ElementTree.fromstring(xml_text)
        except ElementTree.ParseError as e:
            logger.warning(f"XML parse error: {e}")
            return []

        channel = root.find("channel")
        if channel is None:
            logger.warning("No <channel> element in RSS feed")
            return []

        ns = {"j": JOB_NS}
        jobs = []
        for item in channel.findall("item"):
            parsed = self._parse_item(item, ns)
            if parsed:
                jobs.append(parsed)

        return jobs

    def _parse_item(
        self, item: ElementTree.Element, ns: dict
    ) -> Optional[dict]:
        """
        Parse one RSS <item> into a normalized job dict.

        Fields:
          title        → item/title
          company_name → item/job_listing:company
          location     → item/job_listing:location
          job_type     → item/job_listing:job_type
          source_url   → item/link
          signal_date  → item/pubDate (RFC 2822 → ISO)
        """
        title = item.findtext("title") or ""
        link = item.findtext("link") or ""
        company_name = item.findtext("j:company", namespaces=ns) or ""
        location = item.findtext("j:location", namespaces=ns) or ""
        job_type = item.findtext("j:job_type", namespaces=ns) or ""
        guid = item.findtext("guid") or ""
        pub_date_str = item.findtext("pubDate") or ""

        if not title or not link or not company_name:
            return None

        signal_date = datetime.now().strftime("%Y-%m-%d")
        if pub_date_str:
            try:
                signal_date = parsedate_to_datetime(pub_date_str).strftime("%Y-%m-%d")
            except Exception as e:
                logger.warning(f"Failed to parse pubDate '{pub_date_str}': {e}")

        return {
            "guid": guid,
            "company_name": company_name.strip(),
            "title": title.strip(),
            "location": location.strip(),
            "job_type": job_type.strip(),
            "source_url": link.strip(),
            "signal_date": signal_date,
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
        if first["job_type"]:
            data["job_type"] = first["job_type"]

        return Signal(
            company_name=company_name,
            company_domain="",
            category="company_hiring",
            signal_type="hiring",
            source=self.source,
            source_url=first["source_url"],
            title=f"{company_name} is hiring: {len(jobs)} new positions",
            signal_date=first["signal_date"],
            data=data,
        )


async def main():
    """Run the scraper as a standalone script."""
    import asyncio
    import json

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s - %(levelname)s - %(message)s",
    )

    scraper = AuthenticJobsSignalScraper()
    signals = await scraper.scrape()
    print(json.dumps(signals, indent=2))


if __name__ == "__main__":
    import asyncio
    asyncio.run(main())
