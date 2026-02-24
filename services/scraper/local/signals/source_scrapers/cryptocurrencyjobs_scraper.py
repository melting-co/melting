"""
Cryptocurrency Jobs Signal Scraper - Extracts hiring signals from cryptocurrencyjobs.co.

This scraper:
1. Fetches the public RSS feed at /index.xml (no auth required)
2. Parses job title and company from each <item> title ("Job Title at Company")
3. Extracts location from the description text
4. Groups jobs by company and filters to recent postings
5. Returns one hiring signal per company

Key findings:
- Endpoint: GET https://cryptocurrencyjobs.co/index.xml
- ~75 items in the feed covering ~7 days of postings
- Title format: "{Job Title} at {Company}"
- pubDate in RFC 2822 format
- guid is the canonical job URL: /category/company-job-slug/
- No pagination — single feed with all active recent listings

Deduplication: source_url embeds a hash of the company's sorted job titles.
Same job set → same hash → DB ON CONFLICT blocks re-insert.
Changed job set → new hash → new signal inserted.

Usage:
    from local.signals.source_scrapers.cryptocurrencyjobs_scraper import CryptocurrencyJobsSignalScraper

    scraper = CryptocurrencyJobsSignalScraper()
    signals = await scraper.scrape(days=7)
    print(f"Found {len(signals)} signals")
"""

import hashlib
import logging
import re
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from typing import Optional
from xml.etree import ElementTree

import httpx

from .models import Signal

logger = logging.getLogger(__name__)

BASE_URL = "https://cryptocurrencyjobs.co"
RSS_URL = f"{BASE_URL}/index.xml"

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/130.0.0.0 Safari/537.36"
    ),
    "Accept": "application/rss+xml, application/xml, text/xml, */*",
}


class CryptocurrencyJobsSignalScraper:
    """
    Scraper for extracting hiring signals from cryptocurrencyjobs.co RSS feed.

    Fetches the public RSS feed with httpx, parses job listings by splitting
    the title on " at ", and groups jobs by company to emit one hiring signal
    per company. Deduplication is DB-native via a hash of each company's
    current job titles.
    """

    def __init__(self, request_delay: float = 0.0):
        self.request_delay = request_delay
        self.source = "cryptocurrencyjobs"

    async def scrape(
        self,
        days: int = 7,
        min_jobs_per_company: int = 1,
    ) -> list[dict]:
        """
        Scrape cryptocurrencyjobs.co for hiring signals.

        Args:
            days: Only include companies with at least one job posted within
                  this many days. 0 = include all items in the feed.
            min_jobs_per_company: Minimum jobs per company to emit a signal.

        Returns:
            List of signal dicts ready for webhook upload.
        """
        logger.info(f"Starting cryptocurrencyjobs.co scraper (days={days})")

        jobs = await self._fetch_jobs()
        logger.info(f"Fetched {len(jobs)} job listings")

        cutoff = (
            datetime.now(timezone.utc) - timedelta(days=days) if days > 0 else None
        )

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
        """Parse RSS XML and return a list of normalized job dicts."""
        try:
            root = ElementTree.fromstring(xml_text)
        except ElementTree.ParseError as e:
            logger.warning(f"XML parse error: {e}")
            return []

        channel = root.find("channel")
        if channel is None:
            logger.warning("No <channel> element in RSS feed")
            return []

        jobs = []
        for item in channel.findall("item"):
            parsed = self._parse_item(item)
            if parsed:
                jobs.append(parsed)

        return jobs

    def _parse_item(self, item: ElementTree.Element) -> Optional[dict]:
        """
        Parse one RSS <item> into a normalized job dict.

        Title format: "{Job Title} at {Company}"
        e.g. "Staff Full-Stack Engineer at Superstate"
             "Senior Manager, Crypto Accounting at Binance"

        Location is extracted from the description text:
        - "is based in New York City NY"
        - "remotely anywhere in the United States"
        - "is 100% remote" / "100% remote with no geographical restrictions"
        """
        raw_title = item.findtext("title") or ""
        guid = item.findtext("guid") or ""
        description = item.findtext("description") or ""
        pub_date_str = item.findtext("pubDate") or ""

        if not raw_title or not guid:
            return None

        # Split on last " at " — handles titles that contain " at "
        parts = raw_title.rsplit(" at ", 1)
        if len(parts) != 2:
            return None

        job_title, company_name = parts[0].strip(), parts[1].strip()
        if not job_title or not company_name:
            return None

        # Extract category from URL path (e.g. /engineering/, /operations/)
        category_tag = self._extract_category(guid)

        # Extract location from description
        location = self._extract_location(description)

        # Parse pubDate → timezone-aware datetime
        pub_date: Optional[datetime] = None
        if pub_date_str:
            try:
                pub_date = parsedate_to_datetime(pub_date_str)
                if pub_date.tzinfo is None:
                    pub_date = pub_date.replace(tzinfo=timezone.utc)
            except Exception as e:
                logger.warning(f"Failed to parse pubDate '{pub_date_str}': {e}")

        return {
            "job_title": job_title,
            "company_name": company_name,
            "source_url": guid,
            "pub_date": pub_date,
            "signal_date": pub_date.strftime("%Y-%m-%d") if pub_date else datetime.now().strftime("%Y-%m-%d"),
            "category_tag": category_tag,
            "location": location,
        }

    def _extract_category(self, url: str) -> str:
        """Extract job category from URL path (e.g. 'engineering', 'operations')."""
        path = url.replace(BASE_URL, "").lstrip("/")
        parts = path.split("/")
        return parts[0] if parts else ""

    def _extract_location(self, description: str) -> str:
        """Extract location string from the description text."""
        desc_lower = description.lower()

        # "is based in {City, State/Country}"
        m = re.search(r"is based in ([^.]+)\.", description)
        if m:
            return m.group(1).strip()

        # "remotely anywhere in the {Country/Region}"
        m = re.search(r"remotely anywhere in the ([^.]+)\.", description)
        if m:
            return f"{m.group(1).strip()} (Remote)"

        # "remotely anywhere in {Country/Region}"
        m = re.search(r"remotely anywhere in ([^.]+)\.", description)
        if m:
            return f"{m.group(1).strip()} (Remote)"

        # "100% remote with no geographical restrictions" or similar
        if "no geographical restrictions" in desc_lower:
            return "Worldwide (Remote)"

        if "100% remote" in desc_lower or "fully remote" in desc_lower:
            return "Remote"

        return ""

    def _group_by_company(self, jobs: list[dict]) -> dict[str, list[dict]]:
        """Group jobs by lowercased company name."""
        grouped: dict[str, list[dict]] = defaultdict(list)
        for job in jobs:
            key = job["company_name"].lower()
            grouped[key].append(job)
        return dict(grouped)

    def _job_set_hash(self, jobs: list[dict]) -> str:
        """Hash sorted job titles to detect when a company's job set changes."""
        content = "|".join(sorted(j["job_title"] for j in jobs))
        return hashlib.sha256(content.encode()).hexdigest()[:12]

    def _create_signal(self, jobs: list[dict]) -> Signal:
        """Create one hiring signal from a company's job listings."""
        first = jobs[0]
        company_name = first["company_name"]

        # Most recent posting date as signal_date
        signal_date = max(j["signal_date"] for j in jobs)

        job_titles = list(dict.fromkeys(j["job_title"] for j in jobs))[:10]
        locations = list(
            dict.fromkeys(j["location"] for j in jobs if j["location"])
        )[:5]
        categories = list(
            dict.fromkeys(j["category_tag"] for j in jobs if j["category_tag"])
        )[:5]

        data: dict = {
            "job_count": len(jobs),
            "job_titles": job_titles,
        }
        if locations:
            data["locations"] = locations
        if categories:
            data["categories"] = categories

        # Hash-based source_url: same job set → same URL → DB blocks re-insert
        job_hash = self._job_set_hash(jobs)
        company_slug = (
            company_name.lower()
            .replace(" ", "-")
            .replace(",", "")
            .replace(".", "")
        )
        source_url = f"{BASE_URL}/#{company_slug}-{job_hash}"

        position_word = "position" if len(jobs) == 1 else "positions"
        title = f"{company_name} is hiring: {len(jobs)} web3 {position_word} on Cryptocurrency Jobs"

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
    import asyncio
    import json

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s - %(levelname)s - %(message)s",
    )

    parser = argparse.ArgumentParser(description="Cryptocurrency Jobs Signal Scraper")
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

    scraper = CryptocurrencyJobsSignalScraper()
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
    import asyncio
    asyncio.run(main())
